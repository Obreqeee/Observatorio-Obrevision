@echo off
rem Ejecutado desde la raiz del panel. No instala ni descarga paquetes.
rem El ZIP confiable de ObreVision puede heredar la marca de Internet de Windows.
rem Limitar el desbloqueo a las DLL de su propio entorno virtual.
if not exist ".venv\Lib\site-packages\pythonnet\runtime\Python.Runtime.dll" (
 echo ERROR: falta Python.Runtime.dll. Extrae el ZIP completo.
 exit /b 1
)
powershell.exe -NoLogo -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; Get-ChildItem -LiteralPath '.venv' -Recurse -Force -File -Filter '*.dll' | Unblock-File" >nul 2>&1
if errorlevel 1 echo AVISO: no se pudo desbloquear alguna DLL; se comprobara Python.NET.
call :comprobar
if not errorlevel 1 exit /b 0
where py >nul 2>&1
if not errorlevel 1 (
 py -3.11-64 tools\preparar_entorno.py
 if not errorlevel 1 (
  call :comprobar
  if not errorlevel 1 exit /b 0
 )
)
where python >nul 2>&1
if not errorlevel 1 (
 python tools\preparar_entorno.py
 if not errorlevel 1 (
  call :comprobar
  if not errorlevel 1 exit /b 0
 )
)
echo ERROR: no se pudo iniciar el entorno incluido.
echo Comprueba el error de Python.NET anterior, Python 3.11 x64 y WebView2.
exit /b 1
:comprobar
if not exist ".venv\Scripts\python.exe" exit /b 1
".venv\Scripts\python.exe" -c "import sys,struct; assert sys.version_info[:2]==(3,11) and struct.calcsize('P')==8; import clr,webview,mysql.connector,psutil,bcrypt,PIL,openpyxl,dotenv"
exit /b %ERRORLEVEL%
