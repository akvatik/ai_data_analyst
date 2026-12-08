$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    uv run --locked analyst reindex @args
    exit $LASTEXITCODE
} finally { Pop-Location }
