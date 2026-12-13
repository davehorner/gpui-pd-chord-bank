param(
    [ValidateSet("dev","run","check","types","bundle")][string]$Mode = "dev",
    [string]$Shell = ""
)
if ($Shell) { $env:PD_SHELL = $Shell }
$command = if ($Mode -eq "bundle") { "native" } else { $Mode }
python (Join-Path $PSScriptRoot "scripts/build.py") $command
exit $LASTEXITCODE
