$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    uv run --locked analyst validate @args
    exit $LASTEXITCODE
} finally { Pop-Location }
