@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Project virtual environment is missing. Create .venv first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" v2_dashboard.py
pause
