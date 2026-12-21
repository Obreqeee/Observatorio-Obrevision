@echo off
setlocal
cd /d "%~dp0"
call tools\entorno.bat
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m app.secure_config interactivo --check >nul 2>&1
if errorlevel 1 echo Sin credenciales MySQL: se abrira en MODO SIN CONEXION con el catalogo local.
if /i "%~1"=="diagnostico" goto :diagnostico
start "" ".venv\Scripts\pythonw.exe" -m app.desktop
exit /b 0
:diagnostico
".venv\Scripts\python.exe" -u -m app.desktop
set "CODIGO=%ERRORLEVEL%"
echo Registro: runtime\logs\ultimo_inicio.log
pause
exit /b %CODIGO%
:error
pause
exit /b 1
