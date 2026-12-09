@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0"
if errorlevel 1 goto location_error

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Falta Python local. Ejecuta uv sync --locked desde este proyecto.
    set "demo_exit=1"
    goto finish
)

".venv\Scripts\python.exe" -X utf8 "scripts\show_demo_users.py" --csv
set "demo_exit=%errorlevel%"

:finish
popd
if /i not "%~1"=="--no-pause" pause
exit /b %demo_exit%

:location_error
echo ERROR: No se pudo abrir la carpeta de AstroNexus CMC.
if /i not "%~1"=="--no-pause" pause
exit /b 1
