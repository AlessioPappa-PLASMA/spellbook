@echo off
REM Spellbook toolbox launcher (Windows): double-click it.
REM First run: creates a local Python environment (.venv) and installs the dependencies (~2-5 min).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
  if not exist ".venv\Scripts\python.exe" (
    echo Python 3.10 or newer is needed: install it from https://www.python.org/downloads/ ^(tick "Add python.exe to PATH"^).
    pause & exit /b 1
  )
  echo First run: installing the Spellbook toolbox ^(a few minutes, only once^)...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip -q
  ".venv\Scripts\python.exe" -m pip install -r app\requirements.txt -q
  if errorlevel 1 ( echo Installation failed. & rmdir /s /q .venv & pause & exit /b 1 )
)
echo Starting the Spellbook toolbox... ^(close this window to stop it^)
".venv\Scripts\python.exe" -m streamlit run app\spellbook_app.py --browser.gatherUsageStats false
pause
