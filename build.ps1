$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repoRoot

$iconPath = Join-Path $repoRoot "assets\Angular DB Monogram on Black.ico"
if (-not (Test-Path -LiteralPath $iconPath -PathType Leaf)) {
    throw "Application icon not found: $iconPath"
}
$iconPath = (Resolve-Path -LiteralPath $iconPath).Path
$iconData = "$iconPath;assets"

$compilerPaths = @()
if ($env:ISCC_PATH) {
    $compilerPaths += $env:ISCC_PATH
}

$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($compiler) {
    $compilerPaths += $compiler.Source
}

$programFiles = [Environment]::GetFolderPath("ProgramFiles")
$programFilesX86 = [Environment]::GetFolderPath("ProgramFilesX86")
$compilerPaths += @(
    (Join-Path $programFiles "Inno Setup 6\ISCC.exe"),
    (Join-Path $programFilesX86 "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
)

$innoRegistryKeys = @(
    "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1",
    "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1",
    "HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1"
)
foreach ($key in $innoRegistryKeys) {
    $registration = Get-ItemProperty -LiteralPath $key -ErrorAction SilentlyContinue
    if ($registration.InstallLocation) {
        $compilerPaths += (Join-Path $registration.InstallLocation "ISCC.exe")
    }
}

$compilerPath = $null
foreach ($candidatePath in $compilerPaths) {
    if ($candidatePath -and (Test-Path -LiteralPath $candidatePath -PathType Leaf)) {
        $compilerPath = (Resolve-Path -LiteralPath $candidatePath).Path
        break
    }
}

if (-not $compilerPath) {
    throw "Could not find ISCC.exe. Add Inno Setup 6 to PATH or set ISCC_PATH to the full path of ISCC.exe."
}

New-Item -ItemType Directory -Force -Path "build\spec" | Out-Null

python -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --onedir `
    --name Hover `
    --icon $iconPath `
    --add-data $iconData `
    --specpath "build\spec" `
    --distpath "dist" `
    --workpath "build\work" `
    main.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE."
}

& $compilerPath (Join-Path $repoRoot "installer\Hover.iss")
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed with exit code $LASTEXITCODE."
}
