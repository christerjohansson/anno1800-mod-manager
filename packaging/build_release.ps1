#Requires -Version 5.1
<#
.SYNOPSIS
    Bygger en komplett release av Anno Mod Manager:
      1. PyInstaller onedir-build  -> dist\AnnoModManager\AnnoModManager.exe (+ _internal\)
      2. Röktest av exe-filen      -> dolt fönster, kontrollerar att paketlistan renderas
      3. Portabel ZIP              -> release\AnnoModManager-Portable-<version>.zip
      4. Installationsprogram      -> release\AnnoModManager-Setup-<version>.exe (Inno Setup)
      5. SHA256-kontrollsummor     -> release\SHA256SUMS-<version>.txt

.EXAMPLE
    .\packaging\build_release.ps1
    .\packaging\build_release.ps1 -Version 1.1.0
    .\packaging\build_release.ps1 -SkipInstaller   # bara exe + portabel zip

.NOTES
    Krav (engångsinstallation):
      .venv\Scripts\python.exe -m pip install -r requirements-build.txt
      winget install JRSoftware.InnoSetup
#>
[CmdletBinding()]
param(
    [string]$Version = "",
    [switch]$SkipPyInstaller,
    [switch]$SkipPortable,
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

# ---------- Version ----------
$versionFile = Join-Path $Root "VERSION"
if (-not $Version) {
    $Version = (Get-Content $versionFile -Raw).Trim()
}
if ($Version -notmatch '^\d+\.\d+\.\d+$') {
    throw "Ogiltig version '$Version' (format: X.Y.Z, t.ex. 1.0.0)."
}
if ($Version -ne (Get-Content $versionFile -Raw).Trim()) {
    Write-Host "==> Uppdaterar VERSION till $Version"
    [System.IO.File]::WriteAllText($versionFile, "$Version`n", (New-Object System.Text.UTF8Encoding($false)))
}

$python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    # T.ex. i GitHub Actions där Python redan finns i PATH och ingen .venv skapas.
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { $python = $cmd.Source }
    else { throw "Hittar inte .venv\Scripts\python.exe eller python i PATH. Skapa miljön med: py -m venv .venv" }
}

$distDir = Join-Path $Root "dist\AnnoModManager"
$releaseDir = Join-Path $Root "release"
New-Item -ItemType Directory -Force -Path $releaseDir | Out-Null

Write-Host ""
Write-Host "=============================================================="
Write-Host "  Anno Mod Manager - release $Version"
Write-Host "=============================================================="

function Invoke-ExeSmokeTest {
    param([string]$ExePath, [string]$ReportPath, [string]$DataDirArg, [string]$Label)
    if (Test-Path $ReportPath) { Remove-Item -Force $ReportPath }
    $argumentList = @("--smoke-test", "--smoke-report", $ReportPath)
    if ($DataDirArg) { $argumentList += @("--data-dir", $DataDirArg) }
    Write-Host "==> Röktest ($Label): startar exe i dolt fönster..."
    $proc = Start-Process -FilePath $ExePath -ArgumentList $argumentList -PassThru -Wait
    if (-not (Test-Path $ReportPath)) { throw "Röktestet ($Label) skrev ingen rapport (exit $($proc.ExitCode))." }
    $smoke = Get-Content $ReportPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($proc.ExitCode -ne 0 -or -not $smoke.ok) { throw "Röktestet ($Label) misslyckades: $(Get-Content $ReportPath -Raw -Encoding UTF8)" }
    Write-Host "    OK: $($smoke.packages) paket renderade, profil '$($smoke.profile)', titel '$($smoke.title)'"
}

# ---------- 1. PyInstaller (onedir, windowed) ----------
if (-not $SkipPyInstaller) {
    & $python -c "import PyInstaller, webview" 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller eller pywebview saknas i .venv. Kör: .venv\Scripts\python.exe -m pip install -r requirements-build.txt"
    }
    Write-Host "==> [1/4] Bygger AnnoModManager.exe med PyInstaller..."
    & $python -m PyInstaller --noconfirm --clean `
        --distpath (Join-Path $Root "dist") `
        --workpath (Join-Path $Root "build\pyinstaller") `
        (Join-Path $Root "packaging\AnnoModManager.spec")
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller misslyckades." }
}

$exePath = Join-Path $distDir "AnnoModManager.exe"
if (-not (Test-Path $exePath)) { throw "Hittar inte det byggda programmet: $exePath" }

# ---------- 2. Röktest av den byggda exe-filen ----------
$smokeData = Join-Path $Root "build\smoke-data"
if (Test-Path $smokeData) { Remove-Item -Recurse -Force $smokeData }
Invoke-ExeSmokeTest -ExePath $exePath -ReportPath (Join-Path $Root "build\smoke-report.json") -DataDirArg $smokeData -Label "dist"
if (-not (Test-Path (Join-Path $smokeData "profiles\core.json"))) { throw "Röktestet skapade inga standardprofiler i den angivna datamappen." }

# ---------- 3. Portabel ZIP ----------
if (-not $SkipPortable) {
    Write-Host "==> [3/4] Skapar portabel ZIP..."
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $portableName = "AnnoModManager-Portable-$Version"
    $stageRoot = Join-Path $Root "build\portable"
    $stage = Join-Path $stageRoot $portableName
    if (Test-Path $stageRoot) { Remove-Item -Recurse -Force $stageRoot }
    New-Item -ItemType Directory -Force -Path $stage | Out-Null
    Copy-Item -Path (Join-Path $distDir "*") -Destination $stage -Recurse
    Copy-Item -Path (Join-Path $Root "packaging\portable.flag") -Destination (Join-Path $stage "portable.flag")

    # Portabelt läge: data ska hamna i user_data bredvid exe (portable.flag finns).
    $report = Join-Path $Root "build\smoke-report-portable.json"
    Invoke-ExeSmokeTest -ExePath (Join-Path $stage "AnnoModManager.exe") -ReportPath $report -DataDirArg "" -Label "portabel"
    $portableData = Join-Path $stage "user_data"
    if (-not (Test-Path (Join-Path $portableData "profiles\core.json"))) { throw "Portabla läget skapade inga profiler i user_data bredvid exe." }
    Remove-Item -Recurse -Force $portableData

    $portableReadme = @"
Anno Mod Manager $Version – Portable
====================================

Start:
  Double-click AnnoModManager.exe. The app opens in its own window.

Svenska:
  Appen byter mellan modprofiler för Anno 1800 utan att starta spelet.
  Profiler och status sparas i "user_data" bredvid exe-filen (portabelt lage),
  sa att hela mappen kan flyttas till en annan dator eller ett USB-minne.
  Ta inte bort portable.flag om du vill behalla det portabla laget.
  Stang Anno 1800 innan du byter profil.

English:
  The app switches between mod profiles for Anno 1800 without launching the
  game. Profiles and state are stored in the "user_data" folder next to the
  exe (portable mode), so the whole folder can be moved to another PC or USB
  drive. Do not delete portable.flag if you want to keep portable mode.
  Close Anno 1800 before applying a profile.
"@
    [System.IO.File]::WriteAllText((Join-Path $stage "README.txt"), $portableReadme, (New-Object System.Text.UTF8Encoding($false)))

    $zipPath = Join-Path $releaseDir "$portableName.zip"
    if (Test-Path $zipPath) { Remove-Item -Force $zipPath }
    [System.IO.Compression.ZipFile]::CreateFromDirectory(
        $stage, $zipPath, [System.IO.Compression.CompressionLevel]::Optimal, $true
    )
}

# ---------- 4. Installationsprogram (Inno Setup) ----------
if (-not $SkipInstaller) {
    $isccCandidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
    )
    $iscc = $isccCandidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
    if (-not $iscc) {
        $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
        if ($cmd) { $iscc = $cmd.Source }
    }
    if (-not $iscc) {
        throw "Inno Setup (ISCC.exe) hittades inte. Installera med: winget install JRSoftware.InnoSetup"
    }

    Write-Host "==> [4/4] Bygger installationsprogram med Inno Setup..."
    & $iscc "/DMyAppVersion=$Version" "/O$releaseDir" "/FAnnoModManager-Setup-$Version" (Join-Path $Root "packaging\installer.iss")
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup misslyckades." }
}

# ---------- Checksums + sammanfattning ----------
$artifacts = Get-ChildItem $releaseDir -File |
    Where-Object { $_.Name -match "^AnnoModManager-(Setup|Portable)-$([regex]::Escape($Version))" } |
    Sort-Object Name
if ($artifacts) {
    $lines = foreach ($f in $artifacts) {
        $hash = (Get-FileHash $f.FullName -Algorithm SHA256).Hash.ToLower()
        "$hash *$($f.Name)"
    }
    [System.IO.File]::WriteAllLines((Join-Path $releaseDir "SHA256SUMS-$Version.txt"), [string[]]$lines, (New-Object System.Text.ASCIIEncoding))
}

Write-Host ""
Write-Host "Klart! Filer i release\:"
Get-ChildItem $releaseDir -File | Where-Object { $_.Name -match "$([regex]::Escape($Version))" -or $_.Name -like "AnnoModManager-*" } |
    Sort-Object Name |
    ForEach-Object { "  {0,-46} {1,8:N1} MB" -f $_.Name, ($_.Length / 1MB) }
Write-Host ""
