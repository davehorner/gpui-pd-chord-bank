param([int]$Port = 0)
python (Join-Path $PSScriptRoot "scripts/build.py") serve --port $Port
exit $LASTEXITCODE
