@echo off
cd /d "%~dp0"
where py >nul 2>nul || (echo Python is not installed. Get it from https://www.python.org/downloads/ and run this again. & pause & exit /b 1)
if not exist .venv (
  echo First run: setting up. This takes a few minutes.
  py -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt || (pause & exit /b 1)
python -m playwright install chromium || (pause & exit /b 1)
python -m scraper serve
pause
