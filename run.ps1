param(
    [ValidateSet("dev","run","check","types","bundle")][string]$Mode = "dev",
    [string]$Shell = "",
    [switch]$Local
)
if ($Shell) { $env:PD_SHELL = $Shell }
$command = if ($Mode -eq "bundle") { "native" } else { $Mode }
if ($Local) { python (Join-Path $PSScriptRoot "scripts/build.py") $command --local-pd }
else { python (Join-Path $PSScriptRoot "scripts/build.py") $command }
exit $LASTEXITCODE
