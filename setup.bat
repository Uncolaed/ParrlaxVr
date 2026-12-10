@echo off
setlocal
py -3.11 -m venv .venv 2>nul
if errorlevel 1 (
    where uv >nul 2>nul || (echo Install Python 3.11 or uv first. & exit /b 1)
    uv python install 3.11 || exit /b 1
    uv venv --python 3.11 --seed .venv || exit /b 1
)
.venv\Scripts\python.exe -m pip install --upgrade pip || exit /b 1
.venv\Scripts\python.exe -m pip install -r requirements.txt || exit /b 1
.venv\Scripts\python.exe scripts\download_models.py || exit /b 1
echo Setup complete. Run: .venv\Scripts\python.exe main.py
