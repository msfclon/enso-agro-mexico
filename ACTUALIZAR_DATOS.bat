@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

rem Elige el interprete de Python: primero intenta "python" del PATH (asi es
rem como debe funcionar en una maquina nueva tras instalar desde Microsoft
rem Store, ver INSTALAR_EN_OTRA_COMPUTADORA.md); si no esta disponible, cae a
rem la ruta completa conocida en ESTA maquina como respaldo. En una maquina
rem distinta esa ruta de respaldo simplemente no existira y se ignora.
set "PY_CMD="
set "PY_FALLBACK=C:\Users\msfcl\AppData\Local\Microsoft\WindowsApps\python3.12.exe"

where python >nul 2>nul
if !errorlevel! equ 0 set "PY_CMD=python"

if not defined PY_CMD if exist "!PY_FALLBACK!" set "PY_CMD=!PY_FALLBACK!"

if not defined PY_CMD (
    echo ============================================================
    echo   ERROR: no se encontro Python.
    echo   Instala Python 3.12 -- ver INSTALAR_EN_OTRA_COMPUTADORA.md
    echo ============================================================
    pause
    exit /b 1
)

echo ============================================================
echo   Proyecto ENSO -- Actualizar datos (las 5 bases)
echo   Interprete Python: !PY_CMD!
echo ============================================================
echo.

"!PY_CMD!" "%~dp0automatizacion\actualizar_todo.py"

echo.
echo ============================================================
echo   Terminado. Revisa automatizacion\reportes\ para el detalle.
echo ============================================================
pause
