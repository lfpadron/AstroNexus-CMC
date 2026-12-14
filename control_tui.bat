@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0"
if errorlevel 1 exit /b 1
set "UV_CACHE_DIR=%CD%\.cache\uv-pristine"
set "UV_PYTHON_DOWNLOADS=never"
where uv >nul 2>nul
if errorlevel 1 (
    echo Falta uv en PATH. Consulta docs\71-preview-local-operations.md.
    set "tui_exit=1"
    goto finish
)
uv sync --locked
if errorlevel 1 (
    set "tui_exit=1"
    goto finish
)
".venv\Scripts\python.exe" -X utf8 -m scripts.control_tui %*
set "tui_exit=%errorlevel%"
:finish
popd
if not "%tui_exit%"=="0" if not defined ASTRONEXUS_NO_PAUSE pause
exit /b %tui_exit%
