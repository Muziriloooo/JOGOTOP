@echo off
setlocal
cd /d "%~dp0"
call backup.bat || (echo Atualizacao interrompida sem backup. & exit /b 1)
call instalar.bat || exit /b 1
call testar.bat
