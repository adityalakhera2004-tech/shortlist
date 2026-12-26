@echo off
rem Runs backend and frontend test suites. Run scripts\start-demo.bat once first.
setlocal
cd /d "%~dp0..\backend"
if not exist ".venv\Scripts\python.exe" (
  echo Run scripts\start-demo.bat once first to install the backend.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -q -r requirements-dev.txt
set SEMANTIC_BACKEND=tfidf
".venv\Scripts\python.exe" -m pytest -v
cd ..\frontend
call npm test
pause
