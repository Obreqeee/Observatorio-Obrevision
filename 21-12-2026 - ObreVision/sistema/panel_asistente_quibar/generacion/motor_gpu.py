"""Quibar pasa solo a la tarjeta de video (Windows), sin que nadie tenga que ejecutar nada.

Si el equipo tiene una NVIDIA y en motor_llm/ está la versión de llama.cpp para procesador, Quibar lanza
en segundo plano `descargar_motor.py --preparar`: descarga la versión CUDA (o Vulkan), la prueba y la deja
en motor_llm.gpu_listo/ sin tocar la que está en uso. Cuando termina, Quibar cambia de motor en un momento
sin preguntas en curso (unos segundos; mientras tanto responde con las fichas). Si se cerró antes, el cambio
se hace al abrir Quibar la próxima vez. La versión de procesador queda en motor_llm.cpu/ como respaldo.

Sin Internet o si ninguna versión de GPU funciona, se anota en runtime/motor_gpu.json y se vuelve a
intentar recién a las 12 horas. OBV_MOTOR_GPU=no lo desactiva.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from config import BASE, RUNTIME

log = logging.getLogger('obv.llm')
CARPETA = BASE / 'motor_llm'
LISTO = BASE / 'motor_llm.gpu_listo'
RESPALDO_CPU = BASE / 'motor_llm.cpu'
ESTADO = RUNTIME / 'motor_gpu.json'
REINTENTO_S = 12 * 3600
_lanzado = False


def es_gpu(carpeta: Path | None = None) -> bool:
    carpeta = carpeta or CARPETA
    return any(carpeta.glob('ggml-cuda*')) or any(carpeta.glob('ggml-vulkan*'))


def hay_nvidia() -> bool:
    smi = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'nvidia-smi.exe'
    if not (smi.is_file() or shutil.which('nvidia-smi')):
        return False
    try:
        r = subprocess.run([str(smi) if smi.is_file() else 'nvidia-smi', '-L'], capture_output=True, timeout=15,
                           creationflags=0x08000000)
        return r.returncode == 0 and b'GPU' in r.stdout
    except (OSError, subprocess.SubprocessError):
        return False


def _leer_estado() -> dict:
    try:
        return json.loads(ESTADO.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def aplicar_listo() -> bool:
    """Pone en uso el motor de GPU ya probado. Llamar solo con llama-server detenido."""
    if not LISTO.is_dir() or not (LISTO / 'llama-server.exe').is_file():
        return False
    for intento in range(10):                  # Windows suelta los archivos un instante después de cerrar el proceso
        try:
            shutil.rmtree(RESPALDO_CPU, ignore_errors=True)
            if CARPETA.exists():
                CARPETA.rename(RESPALDO_CPU)
            LISTO.rename(CARPETA)
            log.info('Motor de Quibar cambiado a la tarjeta de video (respaldo de CPU en motor_llm.cpu).')
            return True
        except OSError as exc:
            if not CARPETA.exists() and RESPALDO_CPU.exists() and not LISTO.exists():
                break
            if intento == 9:
                log.warning('No se pudo cambiar el motor de Quibar todavía (%s); se intenta al próximo inicio.', exc)
            time.sleep(0.5)
    if not CARPETA.exists() and RESPALDO_CPU.exists():   # nunca quedar sin motor
        RESPALDO_CPU.rename(CARPETA)
    return False


def preparar_en_fondo(al_terminar) -> None:
    """Descarga y prueba el motor de GPU en segundo plano si conviene. al_terminar() se llama si quedó listo."""
    global _lanzado
    if _lanzado or os.name != 'nt' or os.environ.get('OBV_MOTOR_GPU', '').strip().lower() in ('no', '0'):
        return
    if es_gpu() or LISTO.is_dir() or not (BASE / 'descargar_motor.py').is_file():
        return
    est = _leer_estado()
    edad = time.time() - float(est.get('t') or 0)
    if est.get('estado') == 'fallo' and edad < REINTENTO_S:
        return
    if est.get('estado') == 'en_curso' and edad < 2 * 3600:
        return
    _lanzado = True

    def trabajo():
        if not hay_nvidia():
            return
        RUNTIME.mkdir(parents=True, exist_ok=True)
        log.info('Quibar está en el procesador y hay una tarjeta NVIDIA: se prepara el motor de GPU en segundo plano.')
        try:
            with open(RUNTIME / 'descargar_motor_salida.log', 'w', encoding='utf-8', errors='replace') as salida:
                proc = subprocess.Popen([sys.executable, '-X', 'utf8', str(BASE / 'descargar_motor.py'), '--preparar'],
                                        cwd=str(BASE), stdout=salida, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                        creationflags=0x08000000 | 0x00004000)   # sin ventana, prioridad baja
                codigo = proc.wait()
        except OSError as exc:
            log.warning('No se pudo preparar el motor de GPU: %s', exc)
            return
        if codigo == 0 and LISTO.is_dir():
            log.info('Motor de GPU de Quibar listo; se cambia en el próximo momento libre.')
            al_terminar()
        else:
            log.info('El motor de GPU no se pudo preparar: %s', _leer_estado().get('detalle', codigo))
    threading.Thread(target=trabajo, name='motor-gpu', daemon=True).start()
