@echo off
echo.
echo  Smart Hospital AI - First Time Setup
echo  ======================================
echo.
python --version >nul 2>&1
if errorlevel 1 ( echo [ERROR] Install Python 3.10+ from python.org & pause & exit /b 1 )
echo [OK] Python found.
echo Creating virtual environment...
python -m venv venv
call venv\Scripts\activate.bat
python -m pip install --upgrade pip --quiet
echo Installing packages...
pip install -r requirements.txt
echo.
echo  DONE! Run start_all.bat to launch everything.
echo.
pause
