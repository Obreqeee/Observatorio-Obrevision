"""Muestreo local de hardware para el Sistema 1 de ObreVision.

Todas las mediciones ausentes devuelven None (SQL NULL). Ninguna API externa.
Los porcentajes GPU, temperatura y VRAM son del DISPOSITIVO completo.
CPU/RAM del proceso corresponden al PID de Python (no a YOLO exclusivamente).
"""
from __future__ import annotations

import os
import glob


# [obrevision-linux] Jetson: NVML no está soportado; la carga de la GPU integrada se lee
# en sysfs (0-1000) y la temperatura en la zona térmica gpu-thermal. Si no existen, None.
def _jetson_gpu_load_path():
    for patron in ('/sys/devices/platform/gpu.0/load', '/sys/devices/gpu.0/load',
                   '/sys/devices/platform/bus@0/*.gpu/load', '/sys/devices/platform/*.gpu/load'):
        for ruta in sorted(glob.glob(patron)):
            if os.access(ruta, os.R_OK):
                return ruta
    return None


def _jetson_gpu_temp_path():
    for tipo in sorted(glob.glob('/sys/class/thermal/thermal_zone*/type')):
        try:
            with open(tipo, encoding='ascii') as fp:
                if fp.read().strip().lower() in ('gpu-thermal', 'gpu_thermal'):
                    return os.path.join(os.path.dirname(tipo), 'temp')
        except OSError:
            continue
    return None


def _leer_numero(ruta):
    try:
        with open(ruta, encoding='ascii') as fp:
            return float(fp.read().strip())
    except (OSError, ValueError):
        return None


class MonitorHardware:
    def __init__(self):
        self._psutil = None
        self._proceso = None
        self._nvml = None
        self._gpu = None
        self._logical_cpus = max(1, os.cpu_count() or 1)

        try:
            import psutil
            self._psutil = psutil
            self._proceso = psutil.Process(os.getpid())
            # Primera muestra de cpu_percent es de calentamiento.
            self._proceso.cpu_percent(interval=None)
            psutil.cpu_percent(interval=None)
            self._logical_cpus = max(1, psutil.cpu_count(logical=True) or 1)
        except (ImportError, OSError, RuntimeError) as error:
            print(f"[Monitor IA] psutil no disponible: {error}")

        try:
            import pynvml
            pynvml.nvmlInit()
            if pynvml.nvmlDeviceGetCount() > 0:
                self._nvml = pynvml
                self._gpu = pynvml.nvmlDeviceGetHandleByIndex(0)
            else:
                pynvml.nvmlShutdown()
        except Exception as error:
            print(f"[Monitor IA] NVML no disponible: {error}")
            self._nvml = None
            self._gpu = None
        # [obrevision-linux] Respaldo para Jetson cuando NVML no está.
        self._sysfs_carga = _jetson_gpu_load_path() if self._nvml is None else None
        self._sysfs_temp = _jetson_gpu_temp_path() if self._nvml is None else None

    @staticmethod
    def _limitar_pct(valor):
        return min(100.0, max(0.0, float(valor)))

    def tomar_muestra(self):
        datos = {
            "cpu_proceso": None, "cpu_sistema": None, "ram_proceso": None,
            "gpu_utilizacion": None, "vram_utilizada": None,
            "temperatura_gpu": None, "temperatura_cpu": None,
        }
        if self._psutil is not None and self._proceso is not None:
            try:
                cpu_pid = self._proceso.cpu_percent(interval=None)
                datos["cpu_proceso"] = self._limitar_pct(cpu_pid / self._logical_cpus)
                datos["cpu_sistema"] = self._limitar_pct(self._psutil.cpu_percent(interval=None))
                datos["ram_proceso"] = self._proceso.memory_info().rss / (1024 * 1024)
            except Exception as error:
                print(f"[Monitor IA] Error CPU/RAM: {error}")
            try:
                # En Windows suele no estar disponible; en ese caso queda NULL.
                sensores = self._psutil.sensors_temperatures() or {}
                for nombre, valores in sensores.items():
                    if "cpu" in nombre.lower() or "coretemp" in nombre.lower() or "k10temp" in nombre.lower():
                        for sensor in valores:
                            if sensor.current is not None:
                                datos["temperatura_cpu"] = float(sensor.current)
                                break
                    if datos["temperatura_cpu"] is not None:
                        break
            except Exception:
                pass
        if self._nvml is not None and self._gpu is not None:
            try:
                datos["gpu_utilizacion"] = self._limitar_pct(
                    self._nvml.nvmlDeviceGetUtilizationRates(self._gpu).gpu
                )
            except Exception:
                pass
            try:
                datos["vram_utilizada"] = (
                    self._nvml.nvmlDeviceGetMemoryInfo(self._gpu).used / (1024 * 1024)
                )
            except Exception:
                pass
            try:
                datos["temperatura_gpu"] = float(
                    self._nvml.nvmlDeviceGetTemperature(
                        self._gpu, self._nvml.NVML_TEMPERATURE_GPU
                    )
                )
            except Exception:
                pass
        elif self._sysfs_carga or self._sysfs_temp:
            carga = _leer_numero(self._sysfs_carga) if self._sysfs_carga else None
            if carga is not None:
                datos["gpu_utilizacion"] = self._limitar_pct(carga / 10.0)
            temp = _leer_numero(self._sysfs_temp) if self._sysfs_temp else None
            if temp is not None:
                datos["temperatura_gpu"] = temp / 1000.0
        return datos

    def cerrar(self):
        if self._nvml is not None:
            try:
                self._nvml.nvmlShutdown()
            except Exception:
                pass
            self._nvml = None
