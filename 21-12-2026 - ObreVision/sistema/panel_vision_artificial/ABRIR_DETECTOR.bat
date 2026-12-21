@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
if not exist "..\panel_interactivo\contenido\catalogo_local.json" (
  echo Ubica panel_vision_artificial al lado de panel_interactivo.
  pause
  exit /b 1
)
rem Solo MySQL: si MySQL no esta conectado, el visor detecta pero no guarda nada.
rem Videos de respaldo (camara caida): carpeta videos_contingencia.  F8: rendimiento.
set "OBREVISION_VISION_MODE=mysql"
rem Python 3.11: el lanzador py si existe; si no, el del propio entorno del visor.
set "PY311="
where py >nul 2>&1
if not errorlevel 1 py -3.11 -c "import sys" >nul 2>&1 && set "PY311=py -3.11"
if not defined PY311 if exist ".venv\Scripts\python.exe" set "PY311=.venv\Scripts\python.exe"
if not defined PY311 (
  echo No se encontro Python 3.11 de 64 bits. Ejecuta INSTALAR_WINDOWS.bat.
  pause
  exit /b 1
)
%PY311% entorno_windows.py run main.py
if errorlevel 1 pause
