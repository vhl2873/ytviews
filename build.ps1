param()
Set-Location $PSScriptRoot

Write-Host ""
Write-Host "[1/5] Kiem tra PyInstaller..." -ForegroundColor Cyan
$pi = python -c "import PyInstaller; print(1)" 2>$null
if (-not $pi) {
    Write-Host "     Cai PyInstaller..." -ForegroundColor Yellow
    python -m pip install pyinstaller --quiet
}
Write-Host "     OK" -ForegroundColor Green

Write-Host "[2/5] Kiem tra icon..." -ForegroundColor Cyan
if (-not (Test-Path "ytviews.ico")) {
    python scripts\make_icon.py
}
Write-Host "     OK" -ForegroundColor Green

Write-Host "[3/5] Build PyInstaller..." -ForegroundColor Cyan
Remove-Item -Recurse -Force "build","dist" -ErrorAction SilentlyContinue
python -m PyInstaller ytviews.spec --clean --noconfirm
if (-not (Test-Path "dist\ytviews\ytviews.exe")) {
    Write-Host "     BUILD THAT BAI" -ForegroundColor Red
    exit 1
}
Write-Host "     Build OK -> dist\ytviews\" -ForegroundColor Green

Write-Host "[4/5] Them file phu..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force "dist\ytviews\data" | Out-Null
Copy-Item "scripts\INSTALL.bat" "dist\ytviews\INSTALL.bat" -Force
Copy-Item "ytviews.ico"  "dist\ytviews\ytviews.ico"  -Force
"ONE_DG_API_URL=https://1dg.me/api/v2`nAPP_HOST=127.0.0.1`nAPP_PORT=8015" | Out-File -Encoding UTF8 "dist\ytviews\.env.example"
Write-Host "     OK" -ForegroundColor Green

Write-Host "[5/5] Nen thanh ZIP..." -ForegroundColor Cyan
$ver = Get-Date -Format 'yyyyMMdd'
$zip = "ytviews_$ver.zip"
Remove-Item $zip -ErrorAction SilentlyContinue
Compress-Archive -Path "dist\ytviews\*" -DestinationPath $zip
$size = [math]::Round((Get-Item $zip).Length / 1MB, 1)
Write-Host "     $zip ($size MB)" -ForegroundColor Green

Write-Host ""
Write-Host "XONG! File de gui khach: $zip" -ForegroundColor Green
Write-Host "Khach chi can: giai nen -> chay INSTALL.bat -> dung" -ForegroundColor White
Write-Host ""
