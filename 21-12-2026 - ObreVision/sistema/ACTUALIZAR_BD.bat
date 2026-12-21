@echo off
setlocal
cd /d "%~dp0"
title ObreVision - Actualizar base de datos
if not exist "panel_interactivo\.venv\Scripts\python.exe" (
 echo ERROR: falta panel_interactivo\.venv. Este archivo debe estar en la carpeta que contiene los paneles.
 pause
 exit /b 1
)
powershell.exe -NoLogo -NoProfile -NonInteractive -Command "Get-ChildItem -LiteralPath panel_interactivo\.venv -Recurse -Force -File -Filter *.dll | Unblock-File" >nul 2>&1
"panel_interactivo\.venv\Scripts\python.exe" -X utf8 preparar_todo.py --solo-bd
exit /b %ERRORLEVEL%
