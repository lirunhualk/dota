@echo off
setlocal
cd /d "%~dp0"

where npm >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js and npm are required.
  echo Install Node.js 22 or newer, then run this file again.
  pause
  exit /b 1
)

if not exist node_modules (
  echo Installing local dependencies...
  call npm install
  if errorlevel 1 (
    echo [ERROR] Dependency installation failed.
    pause
    exit /b 1
  )
)

node scripts\launch-game.mjs
if errorlevel 1 (
  echo [ERROR] Game startup failed. See the message above.
  pause
  exit /b 1
)

endlocal
