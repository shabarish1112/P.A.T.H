$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$python = Join-Path $projectRoot 'backend\.venv\Scripts\python.exe'
Push-Location (Join-Path $projectRoot 'backend')
try {
    $configuration = & $python -c "import json; from app.core.config import get_settings; s=get_settings(); print(json.dumps({'enabled':s.ollama_enabled,'url':s.ollama_base_url}))"
    if ($LASTEXITCODE -ne 0) { throw 'Could not read Ollama configuration.' }
    $configuration = $configuration | ConvertFrom-Json
} finally { Pop-Location }
if (!$configuration.enabled) { return }
if ($configuration.url -notin @('http://127.0.0.1:11434', 'http://localhost:11434')) { return }
try {
    $null = Invoke-RestMethod "$($configuration.url)/api/version" -TimeoutSec 3
    return
} catch { }
$runtime = Join-Path $projectRoot '.local\ollama\ollama.exe'
if (!(Test-Path -LiteralPath $runtime)) {
    Write-Host 'Local Ollama is not running. P.A.T.H. will use verified fallback guidance.'
    return
}
$values = @{
    OLLAMA_HOST = '127.0.0.1:11434'
    OLLAMA_MODELS = (Join-Path $projectRoot '.local\ollama-models')
    OLLAMA_NUM_PARALLEL = '1'
    OLLAMA_MAX_LOADED_MODELS = '1'
}
$saved = @{}
try {
    foreach ($key in $values.Keys) {
        $saved[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
        [Environment]::SetEnvironmentVariable($key, $values[$key], 'Process')
    }
    Start-Process -FilePath $runtime -ArgumentList 'serve' -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $projectRoot '.local\ollama.log') -RedirectStandardError (Join-Path $projectRoot '.local\ollama-error.log')
} finally {
    foreach ($key in $saved.Keys) { [Environment]::SetEnvironmentVariable($key, $saved[$key], 'Process') }
}
$readyBy = (Get-Date).AddSeconds(20)
do {
    try { $null = Invoke-RestMethod "$($configuration.url)/api/version" -TimeoutSec 2; Write-Host 'Local Ollama is ready.'; return }
    catch { Start-Sleep -Milliseconds 500 }
} while ((Get-Date) -lt $readyBy)
Write-Host 'Ollama did not become ready. P.A.T.H. will use verified fallback guidance.'
