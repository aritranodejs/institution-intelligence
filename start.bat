@echo off
echo Starting Python backend on :8000 ...
start "python-backend" cmd /k "cd /d %~dp0python && .venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000 --reload"
timeout /t 3 /nobreak >nul
echo Starting Node API on :3000 ...
start "node-api" cmd /k "cd /d %~dp0api && npm start"
echo.
echo Open http://127.0.0.1:3000
pause
