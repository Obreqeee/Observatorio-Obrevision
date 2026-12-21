@echo off
setlocal EnableExtensions
cd /d "%~dp0"
call "%~dp0sistema\INSTALAR_WINDOWS.bat" %*
set "RC=%ERRORLEVEL%"
echo.
pause
exit /b %RC%
