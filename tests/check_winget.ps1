# Check winget for real: every listed app exists, and VLC installs, is detected
# and uninstalls through setup.ps1. CI runs this on Windows. It changes the
# machine, so it refuses to run anywhere else.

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

function Get-Vlc {
    param([string]$State)
    $tool = Find-Tool $root | Where-Object Id -EQ vlc
    Write-Host "VLC is '$($tool.State)' $($tool.Installed)"
    if ($tool.State -notin $State.Split()) { exit 1 }
    $tool
}

foreach ($step in @('new', 'latest'), @('ok update', 'uninstall')) {
    $tool = Get-Vlc $step[0]
    $tool.Choice = $step[1]
    Invoke-Work $tool $root
    if ($tool.Failed) { exit 1 }
}
# VLC's uninstaller returns before it is done.
for ($try = 0; $try -lt 12 -and (Get-WingetList) -match 'VideoLAN\.VLC'; $try++) { Start-Sleep 5 }
$null = Get-Vlc new
Write-Host 'VLC was installed, detected and uninstalled.'
exit 0
