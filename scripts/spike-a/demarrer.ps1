# À lancer depuis PowerShell ; le serveur ne quitte jamais l'ordinateur local.
param(
    [Parameter(Mandatory = $true)][string]$ExtensionId,
    [ValidateRange(1024, 65535)][int]$Port = 8765
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$python = Join-Path $root '.venv/Scripts/python.exe'
if (-not (Test-Path $python)) {
    throw "Environnement Python absent. À la racine : py -m venv .venv puis .\.venv\Scripts\python -m pip install -r scripts/spike-a/requirements.txt"
}
& $python (Join-Path $PSScriptRoot 'server.py') --extension-id $ExtensionId --port $Port
exit $LASTEXITCODE
