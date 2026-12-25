param(
    [switch]$Console,
    [string]$Python = 'D:\program\python311\python.exe'
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
Set-Location $root

$python = $Python
$spec = Join-Path $root 'packaging\ScreenshotOCR.spec'
$dist = Join-Path $root 'dist'
$work = Join-Path $root 'build'

if (-not (Test-Path $python)) {
    throw "找不到 Python 解释器: $python"
}
if (-not (Test-Path $spec)) {
    throw "找不到打包配置: $spec"
}

if ($Console) {
    $env:SCREENSHOT_OCR_BUILD_CONSOLE = '1'
} else {
    Remove-Item Env:SCREENSHOT_OCR_BUILD_CONSOLE -ErrorAction SilentlyContinue
}

# 清理旧的 onefile 产物，避免误运行旧 exe
$oldSingleExe = Join-Path $dist 'ScreenshotOCR.exe'
if (Test-Path $oldSingleExe) {
    Remove-Item $oldSingleExe -Force
}

& $python -m PyInstaller --noconfirm --clean --distpath $dist --workpath $work $spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller 构建失败，退出码 $LASTEXITCODE"
}

$appDir = Join-Path $dist 'ScreenshotOCR'
$exe = Join-Path $appDir 'ScreenshotOCR.exe'

if (-not (Test-Path $appDir)) {
    throw "没有找到构建目录: $appDir"
}
if (-not (Test-Path $exe)) {
    throw "没有找到构建产物: $exe"
}

$totalBytes = (Get-ChildItem -Path $appDir -Recurse -File | Measure-Object -Property Length -Sum).Sum
if (-not $totalBytes) { $totalBytes = 0 }

$info = Get-Item $exe
$hash = (Get-FileHash $exe -Algorithm SHA256).Hash

Write-Host ""
Write-Host "构建完成目录: $appDir"
Write-Host "启动程序: $exe"
Write-Host ("EXE 大小: {0:N1} MB" -f ($info.Length / 1MB))
Write-Host ("目录总大小: {0:N1} MB" -f ($totalBytes / 1MB))
Write-Host "SHA256: $hash"
Write-Host ""
Write-Host "分发时请打包整个 dist\ScreenshotOCR 文件夹，不要只复制 exe。"