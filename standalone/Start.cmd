@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  where py >nul 2>&1
  if errorlevel 1 (python -m venv .venv) else (py -3 -m venv .venv)
)
if not exist .venv\Scripts\python.exe goto failed
if not exist .venv\ready (
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto failed
  echo ok>.venv\ready
)
if not exist web\out\index.html (
  pushd web
  call npm ci || goto failed
  call npm run build || goto failed
  popd
)
echo Open http://127.0.0.1:8000 in your browser. Press Ctrl+C here to stop.
.venv\Scripts\python.exe -m uvicorn server:app --host 127.0.0.1 --port 8000
if not errorlevel 1 exit /b
:failed
echo Check the message above and see README.md for setup.
pause
