$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    uv sync --locked
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    uv run --locked analyst doctor
    exit $LASTEXITCODE
} finally { Pop-Location }
