@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set PYTHONUTF8=1
py -3.12 setup09.py browser-check
if errorlevel 1 exit /b 1
