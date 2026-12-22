@echo off
setlocal
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0plan_widget.py"
    exit /b 0
)
where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw -3 "%~dp0plan_widget.py"
    exit /b 0
)
echo Python 3 was not found. Please install Python 3 and try again.
pause
