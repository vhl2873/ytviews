@echo off
setlocal EnableDelayedExpansion
chcp 65001 > nul 2>&1

echo.
echo  ==========================================
echo    ytviews - Cai dat ung dung
echo  ==========================================
echo.

set "APP_DIR=%~dp0"
set "EXE=%APP_DIR%ytviews.exe"
set "ICO=%EXE%"

if not exist "%EXE%" (
  echo [LOI] Khong tim thay ytviews.exe trong thu muc nay.
  echo       Hay giai nen file zip vao mot thu muc roi chay lai INSTALL.bat
  pause
  exit /b 1
)

:: Create data folder
if not exist "%APP_DIR%data\" mkdir "%APP_DIR%data"

:: Create Desktop shortcut
set "DESKTOP=%USERPROFILE%\Desktop"
set "LNK=%DESKTOP%\ytviews.lnk"

powershell -ExecutionPolicy Bypass -NoProfile -Command ^
  "$ws = New-Object -ComObject WScript.Shell; $sc = $ws.CreateShortcut('%LNK%'); $sc.TargetPath = '%EXE%'; $sc.WorkingDirectory = '%APP_DIR%'; $sc.IconLocation = '%ICO%,0'; $sc.Description = 'ytviews - Cham kenh YouTube tu dong'; $sc.Save()" > nul 2>&1

if exist "%LNK%" (
  echo [OK] Da tao shortcut tren Desktop: ytviews
) else (
  echo [CANH BAO] Khong tao duoc shortcut - ban co the chay truc tiep ytviews.exe
)

echo.
echo  Khoi dong ytviews...
echo.
start "" "%EXE%"
exit /b 0
