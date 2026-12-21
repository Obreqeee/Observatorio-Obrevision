"""Descarga el llama-server OFICIAL de llama.cpp para Windows en motor_llm/.

  python descargar_motor.py          versión CPU (funciona en cualquier procesador x64)
  python descargar_motor.py --gpu    usa la tarjeta de video si se puede: prueba CUDA 12 (NVIDIA), luego Vulkan
                                     (NVIDIA, AMD o Intel) y, si ninguna funciona, deja la de CPU
  python descargar_motor.py --cuda   solo CUDA 12 (NVIDIA), con su runtime
  python descargar_motor.py --vulkan solo Vulkan

Con la GPU, Qwen 1.5B responde en 1 a 3 s; en CPU puede tardar 10 a 20 s en equipos modestos.
Lo que pasa en cada intento queda en runtime/descargar_motor.log.

Por qué no llama-cpp-python en Windows: su paquete precompilado usa AVX-512 y en procesadores sin
esa extensión (i5/i7 de 10.ª gen y muchos Ryzen) falla con "0xc000001d instrucción ilegal".
La versión oficial trae una librería por familia de procesador y elige sola al arrancar.
En la Jetson no se usa: allá el instalador compila llama.cpp para ese equipo.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
DESTINO = BASE / 'motor_llm'
API = 'https://api.github.com/repos/ggml-org/llama.cpp/releases/latest'
PAGINA = 'https://github.com/ggml-org/llama.cpp/releases/latest'
UA = {'User-Agent': 'ObreVision-Voice/1.0'}


def _texto(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode('utf-8', 'replace')


def _archivos_de(etiqueta: str) -> dict[str, str]:
    """Archivos de una entrega concreta (API); si la API está limitada, los nombres conocidos."""
    try:
        d = json.loads(_texto(f'https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/{etiqueta}'))
        archivos = {a['name']: a['browser_download_url'] for a in d.get('assets', [])}
        if archivos:
            return archivos
    except Exception:  # noqa: BLE001
        pass
    base = f'https://github.com/ggml-org/llama.cpp/releases/download/{etiqueta}/'
    nombres = [f'llama-{etiqueta}-bin-win-cpu-x64.zip', f'llama-{etiqueta}-bin-win-cuda-12.4-x64.zip',
               'cudart-llama-bin-win-cuda-12.4-x64.zip', f'llama-{etiqueta}-bin-win-vulkan-x64.zip']
    return {n: base + n for n in nombres}


def ultima_version() -> tuple[str, dict[str, str]]:
    """(etiqueta, {nombre_archivo: url}) de la última versión estable con binarios para Windows.

    llama.cpp publica en dos canales: versiones numeradas (v0.7.0...) y compilaciones nocturnas
    (b10566...). La versión numerada que GitHub marca como "última" solo trae nightly-tag.txt, que
    indica qué compilación nocturna le corresponde: los zips de Windows están en esa."""
    try:
        d = json.loads(_texto(API))
        etiqueta, archivos = d['tag_name'], {a['name']: a['browser_download_url'] for a in d.get('assets', [])}
    except Exception as exc:  # noqa: BLE001
        print(f'  (API de GitHub no disponible: {exc}; se usa la página de versiones)')
        with urllib.request.urlopen(urllib.request.Request(PAGINA, headers=UA), timeout=30) as r:
            etiqueta = r.geturl().rstrip('/').rsplit('/', 1)[-1]          # .../releases/tag/v0.7.0
        archivos = {'nightly-tag.txt': f'https://github.com/ggml-org/llama.cpp/releases/download/{etiqueta}/nightly-tag.txt'}
    if not any(re.search(r'-bin-win-', n) for n in archivos):
        if 'nightly-tag.txt' in archivos:
            nocturna = _texto(archivos['nightly-tag.txt']).strip().split()[0]
            if not re.fullmatch(r'b\d+', nocturna):
                raise SystemExit(f'nightly-tag.txt trae algo inesperado: {nocturna[:40]!r}')
            print(f'  Versión {etiqueta} -> compilación {nocturna}')
            return nocturna, _archivos_de(nocturna)
        if re.fullmatch(r'b\d+', etiqueta):
            return etiqueta, _archivos_de(etiqueta)
    return etiqueta, archivos


def elegir(archivos: dict[str, str], tipo: str) -> list[tuple[str, str]] | None:
    """Archivos de la versión pedida: 'cuda', 'vulkan' o 'cpu'. None si esta entrega no la trae."""
    if tipo == 'cuda':
        motor = sorted(n for n in archivos if re.fullmatch(r'llama-b\d+-bin-win-cuda-12\.\d+-x64\.zip', n))
        if not motor:
            return None
        version = re.search(r'cuda-(12\.\d+)', motor[-1]).group(1)
        runtime = [n for n in archivos if n == f'cudart-llama-bin-win-cuda-{version}-x64.zip']
        return [(n, archivos[n]) for n in [motor[-1]] + runtime]
    patron = r'llama-b\d+-bin-win-vulkan-x64\.zip' if tipo == 'vulkan' else r'llama-b\d+-bin-win-cpu-x64\.zip'
    elegidos = [n for n in archivos if re.fullmatch(patron, n)]
    return [(elegidos[0], archivos[elegidos[0]])] if elegidos else None


def bajar(url: str, destino: Path):
    for intento in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r, open(destino, 'wb') as f:
                total, hecho, ultimo = int(r.headers.get('Content-Length') or 0), 0, 0.0
                while bloque := r.read(1 << 20):
                    f.write(bloque); hecho += len(bloque)
                    if time.monotonic() - ultimo > 0.5:
                        pct = f'{hecho * 100 // total:3d} %' if total else ''
                        print(f'\r  {destino.name[:46]:46s} {pct} {hecho / 1e6:7.1f} MB', end='', flush=True)
                        ultimo = time.monotonic()
            print()
            return
        except Exception as exc:  # noqa: BLE001
            print(f'\n  Error descargando ({exc}), intento {intento + 1}/3')
            time.sleep(3)
    raise SystemExit(f'No se pudo descargar {url}')


REGISTRO = BASE / 'runtime' / 'descargar_motor.log'


def anotar(texto: str) -> None:
    try:
        REGISTRO.parent.mkdir(parents=True, exist_ok=True)
        with REGISTRO.open('a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + texto.rstrip() + '\n')
    except OSError:
        pass


def probar(carpeta: Path, tipo: str) -> tuple[bool, str]:
    """¿Arranca llama-server en este equipo y, si es de GPU, ve la tarjeta?
    La primera vez con CUDA, una tarjeta sin código precompilado (GTX 16xx, por ejemplo) compila sus kernels:
    puede tardar varios minutos. Antes se cortaba al minuto y se descartaba la GPU sin motivo."""
    exe = carpeta / 'llama-server.exe'
    entorno = dict(os.environ, CUDA_CACHE_MAXSIZE=str(2 ** 31))
    espera = 900 if tipo != 'cpu' else 120
    if tipo != 'cpu':
        print('  Probando la tarjeta de video (la primera vez puede tardar varios minutos; no cierres la ventana)...')
    for args in (['--list-devices'], ['--version']):
        try:
            r = subprocess.run([str(exe), *args], capture_output=True, timeout=espera, cwd=str(carpeta),
                               env=entorno, creationflags=0x08000000)
        except subprocess.TimeoutExpired:
            return False, f'llama-server {args[0]} no respondió en {espera} s'
        except OSError as exc:
            return False, f'no se pudo ejecutar llama-server: {exc}'
        salida = (r.stdout + r.stderr).decode('utf-8', 'replace')
        anotar(f'[{tipo}] llama-server {args[0]} -> código {r.returncode}\n{salida[-1500:]}')
        if r.returncode != 0:
            if args[0] == '--list-devices':
                continue                                 # versión sin --list-devices: basta con --version
            return False, f'llama-server no arranca (código {r.returncode}): {" ".join(salida.strip().splitlines()[-2:])}'
        if tipo == 'cpu' or args[0] == '--version':
            return True, (salida.strip().splitlines() or [''])[0]
        if re.search(r'\b(CUDA|Vulkan)\d+\b', salida):
            dispositivo = next((l.strip() for l in salida.splitlines() if re.search(r'\b(CUDA|Vulkan)\d+\b', l)), '')
            return True, dispositivo
        return False, 'llama-server arrancó, pero no encontró la tarjeta de video (¿driver de NVIDIA antiguo?)'
    return False, 'sin respuesta'


LISTO = BASE / 'motor_llm.gpu_listo'          # motor de GPU ya probado, esperando que Quibar lo tome
ESTADO = BASE / 'runtime' / 'motor_gpu.json'


def _estado(**datos) -> None:
    try:
        ESTADO.parent.mkdir(parents=True, exist_ok=True)
        ESTADO.write_text(json.dumps(dict(datos, fecha=time.strftime('%Y-%m-%d %H:%M:%S'), t=time.time()), ensure_ascii=False),
                          encoding='utf-8')
    except OSError:
        pass


def instalar(etiqueta: str, archivos: dict[str, str], tipo: str, solo_preparar: bool = False) -> bool:
    elegidos = elegir(archivos, tipo)
    if not elegidos:
        print(f'  La versión {etiqueta} no trae paquete {tipo.upper()} para Windows x64.')
        return False
    print(f'  Versión {etiqueta} ({tipo.upper()}): ' + ', '.join(n for n, _ in elegidos))
    temporal = BASE / 'motor_llm.nuevo'
    shutil.rmtree(temporal, ignore_errors=True)
    temporal.mkdir()
    try:
        for nombre, url in elegidos:
            zip_local = temporal / nombre
            bajar(url, zip_local)
            with zipfile.ZipFile(zip_local) as z:
                for miembro in z.infolist():
                    if not (temporal / miembro.filename).resolve().is_relative_to(temporal.resolve()):
                        raise SystemExit('El paquete descargado trae rutas inseguras.')
                z.extractall(temporal)
            zip_local.unlink()
        exe = next(temporal.rglob('llama-server.exe'), None)
        if not exe:
            raise SystemExit('El paquete descargado no trae llama-server.exe.')
        if exe.parent != temporal:                       # aplanar si venía dentro de una carpeta
            for x in exe.parent.iterdir():
                shutil.move(str(x), temporal / x.name)
        listo, detalle = probar(temporal, tipo)
    except SystemExit as exc:
        listo, detalle = False, str(exc)
    if not listo:
        print(f'  [{tipo.upper()}] no sirve en este equipo: {detalle}')
        anotar(f'[{tipo}] descartado: {detalle}')
        shutil.rmtree(temporal, ignore_errors=True)
        return False
    if solo_preparar:
        shutil.rmtree(LISTO, ignore_errors=True)
        temporal.rename(LISTO)
        print(f'  [OK] llama-server {tipo.upper()} probado; Quibar lo toma solo ({detalle})')
        anotar(f'[{tipo}] preparado: {detalle}')
        return True
    anterior = BASE / 'motor_llm.anterior'
    shutil.rmtree(anterior, ignore_errors=True)
    if DESTINO.exists():
        try:
            DESTINO.rename(anterior)
        except OSError:
            shutil.rmtree(temporal, ignore_errors=True)
            raise SystemExit('No se pudo reemplazar motor_llm: cierra Quibar (y el panel) y vuelve a intentarlo.')
    temporal.rename(DESTINO)
    shutil.rmtree(anterior, ignore_errors=True)
    print(f'  [OK] llama-server {tipo.upper()} listo en motor_llm\\  ({detalle})')
    anotar(f'[{tipo}] instalado: {detalle}')
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    grupo = ap.add_mutually_exclusive_group()
    grupo.add_argument('--gpu', action='store_true', help='CUDA, si no Vulkan, si no CPU')
    grupo.add_argument('--cuda', action='store_true')
    grupo.add_argument('--vulkan', action='store_true')
    grupo.add_argument('--preparar', action='store_true',
                       help='lo usa Quibar en segundo plano: prueba CUDA y luego Vulkan sin tocar el motor en uso')
    a = ap.parse_args()
    if os.name != 'nt':
        print('descargar_motor.py es solo para Windows (en la Jetson el instalador compila llama.cpp).')
        return 0
    print('Buscando la última versión oficial de llama.cpp...')
    if a.preparar:
        _estado(estado='en_curso', pid=os.getpid())
        try:
            etiqueta, archivos = ultima_version()
            for tipo in ('cuda', 'vulkan'):
                if instalar(etiqueta, archivos, tipo, solo_preparar=True):
                    _estado(estado='listo', tipo=tipo)
                    return 0
            _estado(estado='fallo', detalle='ni CUDA ni Vulkan funcionaron (ver runtime/descargar_motor.log)')
        except BaseException as exc:  # noqa: BLE001   sin Internet, GitHub caído...
            _estado(estado='fallo', detalle=f'{type(exc).__name__}: {exc}'[:200])
        return 1
    etiqueta, archivos = ultima_version()
    if a.gpu:
        orden = ['cuda', 'vulkan', 'cpu']
    elif a.cuda:
        orden = ['cuda']
    elif a.vulkan:
        orden = ['vulkan']
    else:
        orden = ['cpu']
    for tipo in orden:
        if instalar(etiqueta, archivos, tipo):
            return 0
    print('  No se pudo instalar llama-server. Detalle en runtime\\descargar_motor.log')
    return 1


if __name__ == '__main__':
    sys.exit(main())
