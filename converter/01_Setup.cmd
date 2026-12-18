@echo off
setlocal
pushd "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
py -3.12 -m venv .venv
if not errorlevel 1 goto install
python -m venv .venv
if errorlevel 1 goto fail
:install
".venv\Scripts\python.exe" -m pip install "vendor\openskp-1.11.0-py3-none-any.whl" Pillow
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -c "import openskp, tkinter; from openskp.create import SkpBuilder"
if errorlevel 1 goto fail
echo Ready. Drag your .blend onto 02_Convert.cmd
goto done
:fail
echo Setup failed. Install 64-bit Python 3.12 with pip, tkinter and py launcher. Check your network.
:done
popd
pause
