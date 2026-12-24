# Serve the map and /find_path on the same Flask origin.
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $python = if (Get-Command py -ErrorAction SilentlyContinue) { 'py' } else { 'python' }
    & $python -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Could not install project dependencies.' }

    $server = Start-Process -NoNewWindow -PassThru -FilePath $python -ArgumentList 'app.py'
    $url = 'http://127.0.0.1:5000/'
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        if ($server.HasExited) { throw 'Flask exited before startup.' }
        try {
            $null = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 1
            break
        } catch {
            Start-Sleep -Milliseconds 250
        }
    }
    if ($server.HasExited) { throw 'Flask exited before startup.' }
    if ($attempt -lt 40) { Start-Process $url }
    else { Write-Warning "Open $url when Flask is ready." }
    $server.WaitForExit()
} finally {
    Pop-Location
}
