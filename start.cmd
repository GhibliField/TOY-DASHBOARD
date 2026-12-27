@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
if not exist ".venv\Scripts\python.exe" goto setup
if not exist ".venv\install-pending" goto run
:setup
call install.cmd auto
if errorlevel 1 goto fail
:run
.venv\Scripts\python.exe -m server
if not errorlevel 1 exit /b 0
:fail
pause
exit /b 1
