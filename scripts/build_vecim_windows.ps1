param(
  [string]$VcpkgRoot = "G:\vcpkg",
  [string]$BuildDir = "build"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Source = Join-Path $Root "cpp\VecIM_core"
$Build = Join-Path $Root $BuildDir
$Toolchain = Join-Path $VcpkgRoot "scripts\buildsystems\vcpkg.cmake"

if (!(Test-Path $Source)) {
  throw "VecIM source not found: $Source"
}
if (!(Test-Path $Toolchain)) {
  throw "vcpkg toolchain not found: $Toolchain"
}

cmake -S $Source -B $Build -DCMAKE_BUILD_TYPE=Release -DCMAKE_TOOLCHAIN_FILE=$Toolchain -DVCPKG_TARGET_TRIPLET=x64-windows
cmake --build $Build --config Release

$Exe = Join-Path $Build "Facade\Release\Facade.exe"
if (Test-Path $Exe) {
  New-Item -ItemType Directory -Path (Join-Path $Root "bin") -Force | Out-Null
  Copy-Item $Exe (Join-Path $Root "bin\Facade.exe") -Force
  Write-Host "Copied Facade.exe to bin\Facade.exe"
} else {
  Write-Warning "Build finished, but Facade.exe was not found at $Exe"
}

