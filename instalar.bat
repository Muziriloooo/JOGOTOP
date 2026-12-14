@echo off
setlocal
cd /d "%~dp0"
python -c "import sys;sys.exit(sys.version_info[:2] < (3,12))" || (echo Instale Python 3.12 ou superior no PATH. & exit /b 1)
node -e "process.exit(Number(process.versions.node.split('.')[0])<22)" || (echo Instale Node.js 24 LTS. & exit /b 1)
if not exist ".env" copy ".env.example" ".env" >nul
if not exist ".venv\Scripts\python.exe" python -m venv .venv
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt || (echo Erro nas dependencias Python. & exit /b 1)
call npm ci || (echo Falha ao instalar o frontend. & exit /b 1)
call npm run build || (echo Falha ao compilar. & exit /b 1)
".venv\Scripts\python.exe" -m alembic upgrade head || (echo Confira banco e variaveis. & exit /b 1)
echo Instalacao concluida. Execute iniciar.bat
