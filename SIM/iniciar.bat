@echo off
setlocal
cd /d "%~dp0" || goto erro
if not exist "run.py" goto erro
if exist ".venv\Scripts\python.exe" goto deps
echo Preparando ambiente Python...
py -3.12 -m venv .venv
if errorlevel 1 python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto erro
:deps
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import sys;sys.exit(0 if sys.version_info >= (3,11) else 1)" || goto erro
fc /b requirements.txt .venv\installed.txt >nul 2>&1
if not errorlevel 1 goto pronto
"%PY%" -m pip install -r requirements.txt || goto erro
copy /y requirements.txt .venv\installed.txt >nul
:pronto
if /i "%~1"=="backup" goto backup
echo Mantenha esta janela aberta para usar o SIM.
set "MODE="
if /i "%~1"=="demo" set "MODE=demo"
"%PY%" run.py browser %MODE%
if errorlevel 1 goto erro
exit /b 0
:backup
"%PY%" run.py backup || goto erro
pause
exit /b 0
:erro
echo Confira a mensagem acima. Extraia o ZIP completo e use Python 3.12 com PATH ativo.
pause
exit /b 1
