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
call backup.bat --sem-pausa || (echo Atualizacao interrompida sem backup. & exit /b 1)
call instalar.bat --sem-pausa || exit /b 1
call testar.bat --sem-pausa
if errorlevel 1 exit /b 1
exit /b 0
