@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo          COD INTEL WINDOWS BUILDER
echo ==========================================
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher was not found.
  echo Use the GitHub Actions workflow in .github\workflows\build-windows.yml
  echo to build CODIntel.exe on a Windows cloud runner without installing Python locally.
  pause
  exit /b 1
)
py -m pip install --upgrade pyinstaller
if errorlevel 1 goto failed
py -m PyInstaller --noconfirm --clean --onefile --windowed --name CODIntel cod_intel.py
if errorlevel 1 goto failed
echo.
echo SUCCESS: dist\CODIntel.exe
echo Copy CODIntel.exe wherever you want and double-click it.
pause
exit /b 0
:failed
echo.
echo BUILD FAILED. Read the error messages above.
pause
exit /b 1
