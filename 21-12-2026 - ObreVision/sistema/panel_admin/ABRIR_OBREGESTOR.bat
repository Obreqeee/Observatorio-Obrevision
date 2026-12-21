@echo off
setlocal
cd /d "%~dp0"
call tools\entorno.bat
if errorlevel 1 goto error
if not exist "..\panel_interactivo\contenido\" (
 echo ERROR: panel_interactivo debe estar junto a panel_admin.
 goto error
)
".venv\Scripts\python.exe" -m app.secure_config admin --check
if errorlevel 1 goto credenciales
if /i "%~1"=="diagnostico" goto diagnostico
start "" ".venv\Scripts\pythonw.exe" -m app.desktop
exit /b 0
:diagnostico
".venv\Scripts\python.exe" -u -m app.desktop
set "CODIGO=%ERRORLEVEL%"
echo Registro: runtime\logs\inicio.log
pause
exit /b %CODIGO%
:credenciales
echo Ejecuta CONFIGURAR_CREDENCIALES.bat.
:error
pause
exit /b 1
