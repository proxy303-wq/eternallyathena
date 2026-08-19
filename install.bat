@echo off
echo ==========================================
echo 🚀 ATHENA-X INSTALLATION SCRIPT
echo ==========================================

REM Check Python
echo 📌 Checking Python version...
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python not found! Please install Python 3.8+
    pause
    exit /b 1
)
echo ✅ Python found

REM Create virtual environment
echo.
echo 📌 Creating virtual environment...
python -m venv venv

REM Activate virtual environment
echo.
echo 📌 Activating virtual environment...
call venv\Scripts\activate

REM Install requirements
echo.
echo 📌 Installing requirements...
pip install --upgrade pip
pip install -r requirements.txt

REM Check .env file
echo.
if exist ".env" (
    echo ✅ .env file found
) else (
    echo ⚠️ .env file not found!
    echo    Copy .env.example to .env and add your credentials:
    echo    copy .env.example .env
    echo    notepad .env
)

echo.
echo ==========================================
echo ✅ INSTALLATION COMPLETE!
echo ==========================================
echo.
echo To run the dashboard:
echo   venv\Scripts\activate
echo   python app.py
echo.
echo To start the bot only:
echo   venv\Scripts\activate
echo   python bot.py
echo.
pause