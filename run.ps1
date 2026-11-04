param([int]$Port = 8000, [switch]$SkipBuild)
$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
Push-Location -LiteralPath $projectRoot
try {
    if (-not $SkipBuild) {
        Push-Location -LiteralPath (Join-Path $projectRoot 'frontend')
        try {
            flutter pub get
            if ($LASTEXITCODE -ne 0) { throw 'Flutter dependencies could not be installed.' }
            flutter build web --release --no-web-resources-cdn
            if ($LASTEXITCODE -ne 0) { throw 'Flutter build failed.' }
        } finally { Pop-Location }
    }
    Push-Location -LiteralPath (Join-Path $projectRoot 'backend')
    try {
        uv sync --frozen --no-dev --python 3.11
        if ($LASTEXITCODE -ne 0) { throw 'Backend dependencies could not be installed.' }
        Write-Host "Open http://127.0.0.1:$Port after the server starts."
        uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port $Port --no-access-log
    } finally { Pop-Location }
} finally { Pop-Location }
