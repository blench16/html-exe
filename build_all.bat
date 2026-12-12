@echo off
setlocal
cd /d "%~dp0"
echo ===== HTML2EXE build =====

if not exist .venv_build\Scripts\python.exe (
    echo [1/4] Creating build environment...
    python -m venv .venv_build
    if errorlevel 1 goto fail
)
call .venv_build\Scripts\activate.bat

echo [2/4] Installing build dependencies...
python -m pip install --no-cache-dir --upgrade pyinstaller pywebview
if errorlevel 1 goto fail

echo [3/4] Building WebView runtime...
python -m PyInstaller --noconfirm --clean --noconsole --onefile --collect-all webview --workpath build\stub --distpath dist --exclude-module tkinter --exclude-module PyQt5 --exclude-module PyQt6 --exclude-module PySide2 --exclude-module PySide6 --exclude-module qtpy --exclude-module numpy --exclude-module pandas --exclude-module matplotlib --exclude-module scipy --exclude-module PIL --exclude-module IPython --name stub stub.py
if errorlevel 1 goto fail
if not exist dist\stub.exe goto fail
for %%F in (dist\stub.exe) do echo stub.exe size: %%~zF bytes

echo [4/4] Building HTML2EXE...
python -m PyInstaller --noconfirm --clean --noconsole --onefile --workpath build\builder --distpath dist --add-data "dist\stub.exe;." --name HTML2EXE builder.py
if errorlevel 1 goto fail
if not exist dist\HTML2EXE.exe goto fail

echo.
echo DONE. Your tool is: dist\HTML2EXE.exe
pause
exit /b 0

:fail
echo.
echo BUILD FAILED. Please copy the error text above and send it to me.
pause
exit /b 1
