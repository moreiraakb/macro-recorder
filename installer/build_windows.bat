@echo off
rem Builds dist\MacroRecorder.exe and dist\MacroRecorder-<version>-Setup.exe (needs Python and Inno Setup 6).
setlocal
cd /d "%~dp0\.."

echo === 1/3 Installing build dependencies ===
python -m pip install -r requirements.txt pyinstaller || goto :error

set PYTHONPATH=src
for /f %%v in ('python -c "from macro_recorder._version import __version__ as v; print(v)"') do set VERSION=%%v
echo Version: %VERSION%

echo === 2/3 Building MacroRecorder.exe ===
python -m PyInstaller --noconfirm --clean --onefile --windowed --name MacroRecorder ^
  --icon assets\logo.ico --hidden-import pystray._win32 --paths src installer\entry.py || goto :error

echo === 3/3 Building the installer ===
set "ISCC="
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC (
  echo Inno Setup 6 was not found. Install it from https://jrsoftware.org/isdl.php and run this script again.
  exit /b 1
)
"%ISCC%" /DAppVersion=%VERSION% installer\installer.iss || goto :error

echo.
echo Done. Files are in the "dist" folder.
exit /b 0

:error
echo.
echo Build failed. Check that Python is installed and on PATH.
exit /b 1
