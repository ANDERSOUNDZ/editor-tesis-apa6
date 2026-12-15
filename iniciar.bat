@echo off
setlocal
cd /d "%~dp0"
title Editor de tesis APA 6
set "HF_HUB_DISABLE_TELEMETRY=1"
set "HF_HUB_DISABLE_SYMLINKS_WARNING=1"
set "VPY=.venv\Scripts\python.exe"

"%VPY%" -c "pass" >nul 2>&1
if not errorlevel 1 goto componentes

call :buscar_python
if not defined PY call :instalar_python
if not defined PY goto sin_python
echo Preparando el programa por primera vez...
%PY% -m venv --clear .venv
if errorlevel 1 goto error_entorno

:componentes
"%VPY%" -c "import pypdf, fastembed, pypdfium2" >nul 2>&1
if not errorlevel 1 goto modelo
echo Instalando componentes. Necesita internet y tarda unos minutos...
"%VPY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 echo AVISO: no se instalo todo. El editor abrira sin lectura de PDF o sin parafrasis.

:modelo
if exist "modelos\.listo" goto abrir
echo Descargando el modelo de parafrasis, unos 240 MB. Solo la primera vez...
"%VPY%" parafrasis.py
if errorlevel 1 goto sin_modelo
echo ok>"modelos\.listo"
goto abrir

:sin_modelo
echo AVISO: no se pudo descargar el modelo. El editor abrira sin parafrasis y se reintentara la proxima vez.

:abrir
"%VPY%" app.py %*
if errorlevel 1 pause
exit /b

:buscar_python
set "PY="
call :probar py -3
if not defined PY call :probar python
if not defined PY call :probar "%LocalAppData%\Programs\Python\Python312\python.exe"
exit /b

:probar
%* -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 set PY=%*
exit /b

:instalar_python
where winget >nul 2>&1
if errorlevel 1 exit /b
echo No se encontro Python 3.10 o superior. Se puede instalar Python 3.12 con winget.
echo Pulsa una tecla para instalarlo, o cierra esta ventana para cancelar.
pause >nul
winget install -e --id Python.Python.3.12 --scope user
call :buscar_python
exit /b

:sin_python
echo No hay Python. Instalalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH"
echo y vuelve a abrir iniciar.bat
pause
exit /b 1

:error_entorno
echo No se pudo preparar el entorno. Comprueba que la carpeta no sea de solo lectura.
pause
exit /b 1
