@echo off
setlocal
cd /d "%~dp0"
call tools\entorno.bat
if errorlevel 1 goto :error
:menu
cls
echo OBREVISION - Configuracion local
echo 1. Configurar credenciales MySQL y PIN
echo 2. Extraer multimedia al Escritorio y al panel
echo 3. Diagnostico MySQL y rutas
echo 4. Abrir con consola de diagnostico
echo 5. Salir
choice /c 12345 /n /m "Opcion: "
if errorlevel 5 exit /b 0
if errorlevel 4 goto :abrir
if errorlevel 3 goto :diagnostico
if errorlevel 2 goto :extraer
if errorlevel 1 goto :credenciales
goto :menu
:credenciales
".venv\Scripts\python.exe" -m app.secure_config interactivo
pause
goto :menu
:extraer
".venv\Scripts\python.exe" -m app.multimedia
pause
goto :menu
:diagnostico
".venv\Scripts\python.exe" -m app.diagnostico_sync
pause
goto :menu
:abrir
call ABRIR_OBREVISION.bat diagnostico
goto :menu
:error
pause
exit /b 1
