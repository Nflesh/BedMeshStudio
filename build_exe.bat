@echo off
setlocal
cd /d "%~dp0"

if not exist "ui\vendor" mkdir "ui\vendor"
if not exist "ui\vendor\echarts.min.js" (
  echo Downloading echarts.min.js...
  powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://cdn.jsdelivr.net/npm/echarts@5.6.0/dist/echarts.min.js' -OutFile 'ui\vendor\echarts.min.js'"
)
if not exist "ui\vendor\echarts-gl.min.js" (
  echo Downloading echarts-gl.min.js...
  powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://cdn.jsdelivr.net/npm/echarts-gl@2.0.9/dist/echarts-gl.min.js' -OutFile 'ui\vendor\echarts-gl.min.js'"
)

set PYI=.venv\Scripts\pyinstaller.exe
if not exist "%PYI%" set PYI=pyinstaller

"%PYI%" --noconfirm --clean --onefile --windowed ^
  --name "KlipperBedMesh" ^
  --icon "icon.ico" ^
  --add-data "ui;ui" ^
  --collect-all webview ^
  --collect-all pythonnet ^
  --collect-all clr_loader ^
  --hidden-import "parser" ^
  app.py

if %ERRORLEVEL% NEQ 0 (
  echo Build failed!
  exit /b %ERRORLEVEL%
)

copy /Y "dist\KlipperBedMesh.exe" "KlipperBedMesh.exe" >nul
rmdir /S /Q build 2>nul
rmdir /S /Q dist 2>nul
del /Q KlipperBedMesh.spec 2>nul

echo Build complete: KlipperBedMesh.exe
