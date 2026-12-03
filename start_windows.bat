@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where py >nul 2>nul
if errorlevel 1 (
  python scripts\start_local.py %*
) else (
  py -3 scripts\start_local.py %*
)
if errorlevel 1 (
  echo Startup failed. Check Python 3.10 or later and Docker Desktop.
  pause
  exit /b 1
)
