@echo off
rem Executive Decision Simulator - double-click to start.
rem First start: installs what it needs into a private folder (.venv). After that it works offline.
cd /d "%~dp0"
title Executive Decision Simulator

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo Python 3.11 or newer is needed. Install it from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH" during installation. Then double-click this file again.
  pause
  exit /b 1
)

%PY% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 or newer is needed. Install it from https://www.python.org/downloads/
  echo Then double-click this file again.
  pause
  exit /b 1
)

rem READY is a copy of requirements.txt, written only after a complete install: an interrupted setup, or an
rem update that changes a version, is installed instead of started half-finished.
set "VPY=.venv\Scripts\python.exe"
set "READY=.venv\setup-complete.txt"
if not exist "%VPY%" goto :setup
fc /b requirements.txt "%READY%" >nul 2>nul && goto :start
echo Updating. This needs internet once...
"%VPY%" -m pip install -r requirements.txt && goto :ready
rem No internet: use what is installed, and try the update again next time.
"%VPY%" -c "import pandas, altair, openpyxl, streamlit.web.cli" >nul 2>nul && echo Update not finished: starting the installed version. && goto :start

:setup
echo First start: setting up. This needs internet once and takes about a minute...
if exist ".venv" rmdir /s /q ".venv"
%PY% -m venv .venv || goto :failed
"%VPY%" -m pip install --upgrade pip >nul
"%VPY%" -m pip install -r requirements.txt || goto :failed

:ready
copy /y requirements.txt "%READY%" >nul

:start
echo Starting... your browser will open. Keep this window open while you work; close it to stop.
echo If no browser opens, go to http://localhost:8501
"%VPY%" -m streamlit run app.py --server.address localhost --server.headless false
pause
exit /b 0

:failed
echo.
echo Setup did not finish. Check the internet connection, then double-click this file again.
if exist ".venv" rmdir /s /q ".venv"
pause
exit /b 1
