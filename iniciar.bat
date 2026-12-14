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
if not exist ".venv\Scripts\python.exe" (echo Execute instalar.bat primeiro. & exit /b 1)
if not exist "dist\index.html" (echo Frontend ausente. Execute instalar.bat. & exit /b 1)
echo Iniciando o SIM. Mantenha esta janela aberta e acesse o endereco exibido pelo servidor.
".venv\Scripts\python.exe" run.py
if errorlevel 1 (echo Falha. Confira as mensagens acima. & exit /b 1)
exit /b 0
