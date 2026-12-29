@echo off
setlocal

set "ROOT_DIR=%~dp0"
cd /d "%ROOT_DIR%" || (
  echo Failed to enter project directory: %ROOT_DIR%
  pause
  exit /b 1
)

where powershell >nul 2>nul
if errorlevel 1 (
  echo PowerShell is required to start LIFEflow AI on Windows.
  echo Install Windows PowerShell or PowerShell 7, then run this file again.
  pause
  exit /b 1
)

if not exist "%ROOT_DIR%run.ps1" (
  echo Missing run.ps1. The project launcher cannot continue.
  pause
  exit /b 1
)

echo Starting LIFEflow AI...
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT_DIR%run.ps1"
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
  echo.
  echo LIFEflow AI failed to start. Check the message above and logs\ if present.
  pause
)

exit /b %EXIT_CODE%
