@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0"
if errorlevel 1 exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Falta el entorno local. Ejecuta uv sync --locked desde este proyecto.
    popd
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -X utf8 -m scripts.preview backup %*
set "preview_exit=%errorlevel%"
popd
if not defined ASTRONEXUS_NO_PAUSE pause
exit /b %preview_exit%
