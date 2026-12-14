@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Execute instalar.bat primeiro. & exit /b 1)
if not exist "dist\index.html" (echo Frontend ausente. Execute instalar.bat. & exit /b 1)
".venv\Scripts\python.exe" maintenance.py backup
if errorlevel 1 (echo Falha. Confira as mensagens acima. & exit /b 1)
