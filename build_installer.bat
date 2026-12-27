@echo off
setlocal
cd /d "%~dp0"
set "ISCC=ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "dist\HTML2EXE.exe" (
  echo Build dist\HTML2EXE.exe with build_all.bat first.
  exit /b 1
)
"%ISCC%" installer\HTML2EXE.iss
if errorlevel 1 exit /b 1
echo Installer: dist\installer\HTML2EXE-Setup-v0.7.0.exe
