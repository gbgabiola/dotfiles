# Check winget for real: every listed app exists, and Sublime Text installs, is
# detected and uninstalls through setup.ps1. CI runs this on Windows. It changes
# the machine, so it refuses to run anywhere else.

if (-not $env:CI) {
    Write-Host 'This installs and removes an app, so it only runs in CI.'
    exit 1
}

$root = Split-Path $PSScriptRoot
. "$root/setup.ps1"
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Write-Host "winget $(winget --version)"

foreach ($tool in Get-ToolList $root | Where-Object Package) {
    if (-not (Get-AppVersion $tool.Package)) {
        Write-Host "winget has no $($tool.Package)."
        exit 1
    }
}
Write-Host 'Every app exists.'

function Get-App {
    param([string]$State)
    $tool = Find-Tool $root | Where-Object Id -EQ sublime-text
    Write-Host "Sublime Text is '$($tool.State)' $($tool.Installed)"
    if ($tool.State -notin $State.Split()) { exit 1 }
    $tool
}

foreach ($step in @('new', 'latest'), @('ok update unknown', 'uninstall')) {
    $tool = Get-App $step[0]
    $tool.Choice = $step[1]
    Invoke-Work $tool $root
    if ($tool.Failed -or $tool.Pending) { exit 1 }
}
$null = Get-App new
Write-Host 'Sublime Text was installed, detected and uninstalled.'
exit 0
