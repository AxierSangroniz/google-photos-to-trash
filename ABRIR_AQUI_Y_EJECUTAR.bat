@echo off
setlocal
set "SCRIPT_DIR=%~dp0"

start "Google Photos a papelera" powershell -NoExit -ExecutionPolicy Bypass -File "%SCRIPT_DIR%ejecutar_borrado_total.ps1"

exit /b 0
