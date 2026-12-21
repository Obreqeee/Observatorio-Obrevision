@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
echo 1. Preparar librerias en .venv (GPU NVIDIA automatica / CPU)
echo 2. Configurar MySQL (opcional)
echo 3. Diagnostico de librerias y conexion
echo 4. Probar modelo best.pt (sin MySQL)
echo 5. Salir
echo 6. Preparar librerias solo CPU (opcional)
choice /C 123456 /N /M "Opcion: "
if errorlevel 6 goto cpu
if errorlevel 5 exit /b 0
if errorlevel 4 goto model
if errorlevel 3 goto diag
if errorlevel 2 goto cred
py -3.11 entorno_windows.py install
goto end
:cpu
py -3.11 entorno_windows.py install-cpu
goto end
:cred
py -3.11 secure_config.py vision
goto end
:diag
py -3.11 entorno_windows.py run tools/diagnostico_windows.py
if errorlevel 1 goto end
py -3.11 entorno_windows.py run tools/comprobar_integracion_ia.py
goto end
:model
set "OBREVISION_VISION_MODE=offline"
py -3.11 entorno_windows.py run tools/probar_modelo.py
:end
set "RESULTADO=%ERRORLEVEL%"
if not "%RESULTADO%"=="0" echo La operacion termino con error. Revisa el mensaje anterior.
pause
exit /b %RESULTADO%
