@echo off
setlocal
cd /d "%~dp0"
call tools\entorno.bat
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m app.secure_config admin
if errorlevel 1 goto error
pause
exit /b 0
:error
pause
exit /b 1
