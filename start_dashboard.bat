@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements-dashboard.txt
if errorlevel 1 goto fail
echo Open http://127.0.0.1:8000 in your browser.
.venv\Scripts\python.exe -m uvicorn portfolio_xray.ui.dashboard:app --host 127.0.0.1 --port 8000
pause
exit /b
:fail
echo Installation failed. Check Python 3.11+ and internet access.
pause
