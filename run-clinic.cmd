@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Follow the environment setup in Readme.md first.
  pause
  exit /b 1
)
if not exist "frontend\out\index.html" (
  pushd frontend
  call npm.cmd ci
  if errorlevel 1 goto failed
  call npm.cmd run build
  if errorlevel 1 goto failed
  popd
)
echo Open http://127.0.0.1:8000 after startup. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -B -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
if errorlevel 1 goto failed
exit /b 0
:failed
echo See the error above. If port 8000 is already in use, check whether the clinic is running.
pause
exit /b 1
