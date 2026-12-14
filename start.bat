@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Creating local Python environment...
  where uv >nul 2>nul
  if %errorlevel%==0 (
    uv venv
    uv sync
  ) else (
    python -m venv .venv
    .venv\Scripts\python.exe -m pip install --upgrade pip
    .venv\Scripts\python.exe -m pip install -e .
  )
)
echo Starting TripWise on http://localhost:3025 ...
".venv\Scripts\python.exe" main.py
