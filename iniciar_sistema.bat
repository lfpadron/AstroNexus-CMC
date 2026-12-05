@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ASTRO_TELEMETRY_DISABLED=1"
set "SITE_MODE=DEMO"
set "PREVIEW_OPEN=--open"
if /i "%~1"=="--no-open" set "PREVIEW_OPEN="
if /i "%~1"=="--help" goto help

pushd "%~dp0"
if errorlevel 1 goto location_error

where node.exe >nul 2>&1
if errorlevel 1 (
    echo ERROR: Se requiere Node.js 24 con npm 11 disponible en PATH.
    goto failed
)
where npm.cmd >nul 2>&1
if errorlevel 1 (
    echo ERROR: No se encontro npm.cmd en PATH.
    goto failed
)
if not exist "frontend\public-site\package.json" (
    echo ERROR: Coloca este archivo en la raiz de AstroNexus CMC.
    goto failed
)

if not exist "frontend\public-site\node_modules\.bin\astro.cmd" (
    echo Instalando las dependencias locales del portal...
    call npm.cmd --prefix frontend/public-site ci
    if errorlevel 1 goto failed
)

echo.
echo AstroNexus CMC - portal en red local
echo Construyendo la version DEMO con los cambios actuales...
call npm.cmd --prefix frontend/public-site run build
if errorlevel 1 goto failed

echo.
echo Iniciando el portal en http://127.0.0.1:4321/
echo En tu celular, conectado al mismo Wi-Fi, abre la direccion Network que aparecera abajo.
echo Si Windows solicita acceso de red para Node.js, permite el acceso en redes privadas.
echo Deja esta ventana abierta mientras uses el portal.
echo Para detenerlo, presiona Ctrl+C y confirma si Windows lo solicita.
echo.
rem Use a separate npm script to avoid passing --host twice to Astro.
call npm.cmd --prefix frontend/public-site run preview:lan -- --port 4321 %PREVIEW_OPEN%
if errorlevel 1 goto failed
popd
exit /b 0

:failed
echo.
echo No se pudo iniciar el portal. Revisa el mensaje anterior.
popd
pause
exit /b 1

:location_error
echo ERROR: No se pudo abrir la carpeta de AstroNexus CMC.
pause
exit /b 1

:help
echo AstroNexus CMC - iniciar el portal en red local
echo Uso: iniciar_sistema.bat [--no-open ^| --help]
echo Instala dependencias si faltan, construye la DEMO y abre el navegador.
echo En el celular usa la direccion Network, conectado al mismo Wi-Fi.
echo --no-open inicia el portal sin abrir el navegador.
echo Requiere Node.js 24 y npm 11. Detener con Ctrl+C.
exit /b 0
