@echo off
setlocal
call :executar
set "resultado=%errorlevel%"
echo.
if not "%resultado%"=="0" echo SIM - Falha em %~n0. Confira o erro acima.
if /i not "%~1"=="--sem-pausa" pause
exit /b %resultado%

:executar
cd /d "%~dp0" || exit /b 1
if not exist "run.py" (echo Extraia o ZIP completo antes de executar. & exit /b 1)
set "PYTHON=python"
py -3.12 -V >nul 2>&1 && set "PYTHON=py -3.12"
%PYTHON% -c "import sys;sys.exit(sys.version_info[:2] < (3,12))" || (echo Instale Python 3.12 ou superior no PATH. & exit /b 1)
node -e "const [major,minor]=process.versions.node.split('.').map(Number); process.exit(major>22 || (major===22 && minor>=12) ? 0 : 1)" || (echo Instale Node.js 24 LTS. & exit /b 1)
if not exist ".env" copy ".env.example" ".env" >nul
if not exist ".venv\Scripts\python.exe" %PYTHON% -m venv .venv
if not exist ".venv\Scripts\python.exe" (echo Falha ao criar ambiente Python. & exit /b 1)
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt || (echo Erro nas dependencias Python. & exit /b 1)
call npm ci || (echo Falha ao instalar o frontend. & exit /b 1)
call npm run build || (echo Falha ao compilar. & exit /b 1)
".venv\Scripts\python.exe" -m alembic upgrade head || (echo Confira banco e variaveis. & exit /b 1)
echo Instalacao concluida. Execute iniciar.bat
exit /b 0
