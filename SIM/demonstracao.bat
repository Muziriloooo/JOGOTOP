@echo off
cd /d "%~dp0"
set "SIM_DATABASE=sqlite:///demo.db"
call iniciar.bat demo
