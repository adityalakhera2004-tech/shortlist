@echo off
rem Shortlist demo launcher (Windows)
rem   scripts\start-demo.bat            TF-IDF engine (deterministic; matches the published benchmark)
rem   scripts\start-demo.bat --minilm   all-MiniLM-L6-v2 with TF-IDF fallback (first run downloads ~2 GB)
setlocal
cd /d "%~dp0.."
title Shortlist demo launcher

set "ENGINE=tfidf"
set "REQ=requirements-lite.txt"
if /i "%~1"=="--minilm" (
  set "ENGINE=auto"
  set "REQ=requirements.txt"
)

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo ERROR: Python 3.10-3.13 is not installed. Get it from https://www.python.org/downloads/
  echo        During setup, tick "Add python.exe to PATH".
  goto :fail
)
%PY% -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)"
if errorlevel 1 (
  echo ERROR: Python 3.10-3.13 is required.
  %PY% --version
  goto :fail
)
where npm >nul 2>nul
if errorlevel 1 (
  echo ERROR: Node.js 18+ is not installed. Get it from https://nodejs.org/
  goto :fail
)

echo.
echo [1/4] Setting up the Python backend (%REQ%) ...
cd backend
if not exist ".venv\Scripts\python.exe" (
  %PY% -m venv .venv
  if errorlevel 1 goto :fail
)
".venv\Scripts\python.exe" -m pip install -q --upgrade pip
if "%ENGINE%"=="auto" ".venv\Scripts\python.exe" -m pip install -q torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
".venv\Scripts\python.exe" -m pip install -q -r %REQ%
if errorlevel 1 (
  echo ERROR: pip install failed. Check your internet connection.
  goto :fail
)

echo [2/4] Starting the API on http://localhost:8000 (engine: %ENGINE%) ...
start "Shortlist API - keep this window open" cmd /k "set SEMANTIC_BACKEND=%ENGINE%&& .venv\Scripts\python.exe -m uvicorn app.main:app --port 8000"

echo [3/4] Setting up the React frontend ...
cd ..\frontend
if not exist "node_modules" (
  call npm install --no-audit --no-fund
  if errorlevel 1 (
    echo ERROR: npm install failed. Check your internet connection.
    goto :fail
  )
)

echo [4/4] Starting the web app on http://localhost:5173 ...
start "Shortlist UI - keep this window open" cmd /k "npx vite --port 5173 --strictPort"

echo.
echo Waiting for the servers to start ...
timeout /t 10 /nobreak >nul
start "" http://localhost:5173
echo.
echo Shortlist is running at http://localhost:5173
echo API documentation:      http://localhost:8000/api/docs
echo.
echo To stop the demo, close the two server windows.
pause
exit /b 0

:fail
echo.
echo Setup did not finish. Read the message above, fix it, and run start-demo.bat again.
pause
exit /b 1
