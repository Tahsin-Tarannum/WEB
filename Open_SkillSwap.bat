@echo off
setlocal
cd /d "%~dp0"
title SkillSwap - Local Website
set "PY=%CD%\.venv\Scripts\python.exe"
if exist "%PY%" goto packages

echo First-time setup. This can take a few minutes...
py -3.13 -m venv .venv
if exist "%PY%" goto packages
py -3.12 -m venv .venv
if exist "%PY%" goto packages
python -c "import sys; sys.exit(0 if sys.version_info[:2] in [(3,12),(3,13)] else 1)"
if errorlevel 1 goto python_error
python -m venv .venv
if not exist "%PY%" goto python_error

:packages
"%PY%" -c "import django, PIL, cloudinary, tzdata; assert django.VERSION[:2] == (5, 2)" >nul 2>&1
if not errorlevel 1 goto open
echo Installing the required software. Please keep your internet connection on...
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto setup_error

:open
"%PY%" -m skillswap.launch
if errorlevel 1 goto setup_error
exit /b 0

:python_error
echo Python 3.13 or 3.12 is required. Install Python and try again.
pause
exit /b 1

:setup_error
echo Could not open SkillSwap. Please send a screenshot of this window.
pause
exit /b 1
