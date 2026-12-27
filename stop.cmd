@echo off
setlocal
cd /d "%~dp0"
.venv\Scripts\python.exe -m tools.stop
if errorlevel 1 pause
