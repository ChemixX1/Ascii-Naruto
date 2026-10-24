@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
where py >nul 2>nul
if errorlevel 1 goto comprobar_python
py -c "import sys" >nul 2>nul
if not errorlevel 1 goto ejecutar_py

:comprobar_python
where python >nul 2>nul
if errorlevel 1 goto comprobar_incluido
python -c "import sys" >nul 2>nul
if not errorlevel 1 goto ejecutar_python

:comprobar_incluido
if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" goto ejecutar_incluido
echo No se encuentra Python. Instala Python 3.12 o superior con Tcl/Tk.
echo Despues ejecuta: python -m pip install -r requirements.txt
pause
exit /b 1

:ejecutar_py
py iniciar.py %*
goto finalizar

:ejecutar_python
python iniciar.py %*
goto finalizar

:ejecutar_incluido
"%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" iniciar.py %*
goto finalizar

:finalizar
set "resultado=%errorlevel%"
if not "%resultado%"=="0" pause
exit /b %resultado%
