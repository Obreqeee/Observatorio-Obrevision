@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "RUNNER=%~dp0sistema\INSTALAR_WINDOWS.bat"
if not exist "%RUNNER%" set "RUNNER=%~dp0INSTALAR_WINDOWS.bat"
:menu
cls
echo ====================================
echo    SUITE COLBUN - MANTENIMIENTO
echo ====================================
echo 1. Verificar instalacion
echo 2. Reparar dependencias y modelos
echo 3. Configurar base de datos local
echo 4. Conectar ObreGestor a Jetson
echo 5. Actualizar accesos directos
echo 6. Instalacion completa / actualizar
echo 0. Salir
choice /c 1234560 /n /m "Selecciona: "
if errorlevel 7 exit /b 0
if errorlevel 6 (call "%RUNNER%" todo & goto resultado)
if errorlevel 5 (call "%RUNNER%" accesos & goto resultado)
if errorlevel 4 (call "%RUNNER%" jetson & goto resultado)
if errorlevel 3 (call "%RUNNER%" bd & goto resultado)
if errorlevel 2 (call "%RUNNER%" entornos & goto resultado)
if errorlevel 1 (call "%RUNNER%" verificar & goto resultado)
:resultado
echo.
pause
goto menu
