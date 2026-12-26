#Requires -Version 5.1
<#
.SYNOPSIS
    Kör enhetstesterna för Anno Mod Manager (katalog, profiler, pausmekanism, loggläsning, CLI och API).
    Testerna använder bara standardbiblioteket, så inget behöver installeras.

.EXAMPLE
    .\packaging\smoke_test.ps1
    .\packaging\smoke_test.ps1 -Python python      # t.ex. i GitHub Actions
#>
[CmdletBinding()]
param(
    [string]$Python = ""
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

if (-not $Python) {
    $venv = Join-Path $Root ".venv\Scripts\python.exe"
    if (Test-Path $venv) {
        $Python = $venv
    } else {
        $cmd = Get-Command python -ErrorAction SilentlyContinue
        if ($cmd) { $Python = $cmd.Source }
        else { throw "Hittar ingen Python. Skapa .venv eller ange -Python python." }
    }
}

Write-Host "==> Python: $Python"
& $Python -X utf8 -m unittest discover -s tests
if ($LASTEXITCODE -ne 0) { throw "Enhetstesterna misslyckades." }
Write-Host "==> Alla enhetstester är gröna."
