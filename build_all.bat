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

echo [3/4] Building runtimes...
python -m PyInstaller --noconfirm --clean --workpath build\browser --distpath dist stub_browser.spec
if errorlevel 1 goto fail
if not exist dist\stub_browser.exe goto fail
python -m PyInstaller --noconfirm --clean --workpath build\stub --distpath dist stub.spec
if errorlevel 1 goto fail
if not exist dist\stub.exe goto fail
for %%F in (dist\stub.exe) do echo stub.exe size: %%~zF bytes

echo [4/4] Building HTML2EXE...
python -m PyInstaller --noconfirm --clean --workpath build\builder --distpath dist HTML2EXE.spec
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
