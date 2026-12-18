param(
    [switch]$Console
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
Set-Location $root

$python = Join-Path $root '.venv\Scripts\python.exe'
$spec = Join-Path $root 'packaging\ScreenshotOCR.spec'
$dist = Join-Path $root 'dist'
$work = Join-Path $root 'build'

if (-not (Test-Path $python)) {
    throw "找不到虚拟环境: $python。请先执行 README 的安装步骤。"
}
if (-not (Test-Path $spec)) {
    throw "找不到打包配置: $spec"
}

if ($Console) {
    $env:SCREENSHOT_OCR_BUILD_CONSOLE = '1'
} else {
    Remove-Item Env:SCREENSHOT_OCR_BUILD_CONSOLE -ErrorAction SilentlyContinue
}

& $python -m PyInstaller --noconfirm --clean --distpath $dist --workpath $work $spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller 构建失败，退出码 $LASTEXITCODE"
}

$exe = Join-Path $dist 'ScreenshotOCR.exe'
if (-not (Test-Path $exe)) {
    throw "没有找到构建产物: $exe"
}

$info = Get-Item $exe
$hash = (Get-FileHash $exe -Algorithm SHA256).Hash
Write-Host ""
Write-Host "构建完成: $exe"
Write-Host ("大小: {0:N1} MB" -f ($info.Length / 1MB))
Write-Host "SHA256: $hash"
