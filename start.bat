@echo off
title TubeGrab server
cd /d "%~dp0"
where python >nul 2>nul || (echo Python niet gevonden. Installeer het via https://www.python.org/downloads/ en vink "Add python.exe to PATH" aan. & pause & exit /b 1)
if not exist .venv python -m venv .venv
echo Bezig met installeren / updaten...
.venv\Scripts\python -m pip install -q --upgrade pip
.venv\Scripts\python -m pip install -q -U -r server\requirements.txt
echo.
echo   TubeGrab draait op  http://localhost:8000   (stoppen: sluit dit venster)
echo.
start "" cmd /c "timeout /t 4 >nul & start http://localhost:8000"
cd server
..\.venv\Scripts\python -m uvicorn app:app --host 127.0.0.1 --port 8000
pause
