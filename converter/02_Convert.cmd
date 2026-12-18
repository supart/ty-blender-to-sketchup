@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
if not exist "%~dp0.venv\Scripts\python.exe" (
 echo Run 01_Setup.cmd first.
 pause
 exit /b 1
)
"%~dp0.venv\Scripts\python.exe" "%~dp0convert.py" %*
if errorlevel 1 echo Conversion failed. See messages above.
pause
