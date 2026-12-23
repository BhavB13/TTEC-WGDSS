<#
Builds the WGDSS installer on Windows.

Needs Python 3.12 with backend/requirements-build.txt, Node 22 and Inno Setup 6.
  -Python          the Python to use (default: the project's own)
  -ProgramOnly     stop before the installer, which needs no Inno Setup
  -SkipPages       use the web pages already built in frontend/dist
#>
param(
    [string]$Python,
    [switch]$ProgramOnly,
    [switch]$SkipPages
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$build = Join-Path $PSScriptRoot "build"
$output = Join-Path $PSScriptRoot "output"
if (-not $Python) { $Python = Join-Path $root "backend\venv\Scripts\python.exe" }
New-Item -ItemType Directory -Force $build, $output | Out-Null

function Invoke-Step([string]$Name, [scriptblock]$Step) {
    Write-Host "== $Name" -ForegroundColor Cyan
    & $Step
    if ($LASTEXITCODE -ne 0) { throw "$Name failed ($LASTEXITCODE)" }
}

$text = Get-Content (Join-Path $root "backend\app\core\version.py") -Raw
if ($text -notmatch 'VERSION = "(\d+)\.(\d+)\.(\d+)"') { throw "No version found" }
$version = "$($Matches[1]).$($Matches[2]).$($Matches[3])"
$numbers = "$($Matches[1]), $($Matches[2]), $($Matches[3]), 0"
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($numbers), prodvers=($numbers), mask=0x3f, flags=0x0,
                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
          StringStruct('FileDescription', 'WGDSS decision support'),
          StringStruct('FileVersion', '$version'),
          StringStruct('ProductName', 'WGDSS'),
          StringStruct('ProductVersion', '$version')])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"@ | Out-File (Join-Path $build "version.txt") -Encoding ascii

if (-not $SkipPages) {
    Push-Location (Join-Path $root "frontend")
    try {
        Invoke-Step "Install page packages" { npm.cmd ci --no-fund --no-audit }
        Invoke-Step "Build the pages" { npm.cmd run build }
    }
    finally { Pop-Location }
}

Invoke-Step "Pack the program" {
    & $Python -m PyInstaller --noconfirm --clean --log-level WARN `
        --distpath $build --workpath (Join-Path $build "work") (Join-Path $PSScriptRoot "wgdss.spec")
}
if ($ProgramOnly) { return }

$places = @(
    (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
)
$compiler = $places | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $compiler) { throw "Inno Setup 6 was not found. Get it from https://jrsoftware.org" }
Invoke-Step "Make the installer" {
    & $compiler /Q "/DVersion=$version" "/O$output" (Join-Path $PSScriptRoot "wgdss.iss")
}
$file = Join-Path $output "WGDSS-Setup-$version.exe"
$hash = (Get-FileHash $file -Algorithm SHA256).Hash
"$hash  WGDSS-Setup-$version.exe" | Out-File "$file.sha256" -Encoding ascii
Write-Host "Ready: $file" -ForegroundColor Green
