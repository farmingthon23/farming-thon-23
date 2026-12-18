@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set PYTHONUTF8=1
py -3.12 setup09.py setup
if errorlevel 1 echo Check Python 3.12 and the error above.
pause
