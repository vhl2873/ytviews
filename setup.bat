@echo off
setlocal EnableDelayedExpansion
chcp 65001 > nul 2>&1
title ytviews - Cai dat

echo.
echo  ============================================
echo    ytviews  ^|  Cai dat ung dung
echo  ============================================
echo.

set "APP_DIR=%~dp0"

:: ── kiem tra Python ──────────────────────────────────────────────────────────
python --version > nul 2>&1
if errorlevel 1 (
    echo  [LOI] Chua cai Python 3.
    echo        Tai ve tai: https://www.python.org/downloads/
    echo        Nho tick "Add Python to PATH" khi cai.
    echo.
    pause
    exit /b 1
)
for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo  [OK] Python %PYVER%

:: ── cai thu vien ─────────────────────────────────────────────────────────────
echo.
echo  [1/3] Cai dat thu vien (co the mat 1-2 phut)...
pip install -r "%APP_DIR%requirements.txt" --quiet --disable-pip-version-check
if errorlevel 1 (
    echo  [LOI] Cai dat thu vien that bai. Kiem tra ket noi internet.
    pause
    exit /b 1
)
echo  [OK] Thu vien da san sang

:: ── tao thu muc data ─────────────────────────────────────────────────────────
if not exist "%APP_DIR%data\" mkdir "%APP_DIR%data"
for %%f in (config auto_rules auto_ordered seen_videos notifications user_prefs order_statuses) do (
    if not exist "%APP_DIR%data\%%f.json" echo {}> "%APP_DIR%data\%%f.json"
)
if not exist "%APP_DIR%data\order_history.json"   echo {"items": []}> "%APP_DIR%data\order_history.json"
if not exist "%APP_DIR%data\youtube_channels.json" echo {"items": []}> "%APP_DIR%data\youtube_channels.json"

:: ── tim pythonw.exe ──────────────────────────────────────────────────────────
for /f "delims=" %%p in ('python -c "import sys,os; print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))"') do set PYTHONW=%%p
if not exist "!PYTHONW!" (
    set PYTHONW=pythonw.exe
)
echo  [OK] Launcher: !PYTHONW!

:: ── tao VBS launcher (chay khong cua so den) ─────────────────────────────────
set "VBS=%APP_DIR%ytviews_start.vbs"
(
    echo Set ws = CreateObject^("WScript.Shell"^)
    echo ws.Run """!PYTHONW!""" ^& " """ ^& "%APP_DIR%ytviews.pyw""", 0, False
) > "%VBS%"

:: ── tao shortcut Desktop ─────────────────────────────────────────────────────
set "DESKTOP=%USERPROFILE%\Desktop"
set "LNK=%DESKTOP%\ytviews.lnk"
set "ICO=%APP_DIR%ytviews.ico"

powershell -ExecutionPolicy Bypass -NoProfile -Command ^
  "$ws=New-Object -ComObject WScript.Shell; $sc=$ws.CreateShortcut('%LNK%'); $sc.TargetPath='wscript.exe'; $sc.Arguments='\"%VBS%\"'; $sc.WorkingDirectory='%APP_DIR%'; $sc.IconLocation='%ICO%,0'; $sc.Description='ytviews - Cham kenh YouTube tu dong'; $sc.Save()" > nul 2>&1

if exist "%LNK%" (
    echo  [OK] Shortcut Desktop da tao: ytviews
) else (
    echo  [CANH BAO] Khong tao duoc shortcut - chay truc tiep ytviews.pyw
)

:: ── khoi dong ung dung ───────────────────────────────────────────────────────
echo.
echo  [2/3] Tao shortcut hoan tat
echo  [3/3] Khoi dong ytviews...
echo.
start "" wscript.exe "%VBS%"

echo  ============================================
echo   Cai dat hoan tat!
echo.
echo   - Bieu tuong ytviews xuat hien o goc phai
echo     thanh taskbar (system tray)
echo   - Nhan doi vao icon de mo Dashboard
echo   - Tat cua so: ung dung van chay nen
echo   - Shortcut da them vao Desktop
echo  ============================================
echo.
pause
