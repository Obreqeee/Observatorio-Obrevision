@echo off
setlocal
cd /d "%~dp0"
call tools\entorno.bat
if errorlevel 1 goto fin
if not exist "..\panel_interactivo\contenido\" (
 echo ERROR: panel_interactivo debe estar junto a panel_admin.
 goto fin
)
".venv\Scripts\python.exe" -m app.secure_config admin --check
if errorlevel 1 (
 echo Ejecuta CONFIGURAR_CREDENCIALES.bat primero.
 goto fin
)
".venv\Scripts\python.exe" -X utf8 tools\importar_cantos_locales.py %*
:fin
pause
