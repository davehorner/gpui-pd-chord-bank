param([string]$PdRoot = (Join-Path $PSScriptRoot "../gpui-pd"))
$env:PD_ROOT = $PdRoot
python (Join-Path $PSScriptRoot "scripts/build.py") web
exit $LASTEXITCODE
