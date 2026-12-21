@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Suite Colbun - Instalador Windows
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0preparar_windows.ps1" %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" echo [AVISO] Instalacion con pendientes o errores. Revisa la salida.
exit /b %RC%
