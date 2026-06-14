@echo off
echo.
echo  Smart Hospital AI - Starting Services
echo  ========================================
echo.
if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
    echo [OK] venv activated.
) else (
    echo [WARN] Run setup.bat first.
)
echo [1/3] Starting Backend...
start "Backend" cmd /k "python run.py"
timeout /t 5 /nobreak >nul
echo [2/3] Starting Dashboard...
start "Dashboard" cmd /k "streamlit run dashboard/app.py"
timeout /t 2 /nobreak >nul
echo [3/3] Starting AI Detection (mock mode)...
start "AI" cmd /k "python main.py --mock --no-backend --interval 5"
echo.
echo  Dashboard:  http://localhost:8501
echo  API Docs:   http://localhost:8000/docs
echo.
echo  To use video: change --mock to --video in this file
echo  To use webcam: remove --mock flag
echo.
pause
