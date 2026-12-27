@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
python -c "import sys;assert sys.version_info[:2]==(3,12)" >nul 2>&1
if not errorlevel 1 goto direct
py -3.12 -V >nul 2>&1
if not errorlevel 1 goto create
winget install --id Python.Python.3.12 -e --scope user --accept-package-agreements --accept-source-agreements || goto fail
:create
py -3.12 -m venv .venv && goto deps
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
 "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" -m venv .venv || goto fail
 goto deps
)
goto fail
:direct
python -m venv .venv || goto fail
:deps
if not exist ".venv\Scripts\python.exe" goto fail
.venv\Scripts\python.exe -c "from pathlib import Path;Path('.venv/install-pending').touch()" || goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
.venv\Scripts\python.exe -c "from server.app import Dashboard; import uvicorn, qrcode" || goto fail
.venv\Scripts\python.exe -c "from pathlib import Path;Path('.venv/install-pending').unlink()" || goto fail
echo Ready. Run start.cmd.
if "%~1"=="" pause
exit /b 0
:fail
echo Install Python 3.12 x64 from python.org and check network. Then try again.
if "%~1"=="" pause
exit /b 1
