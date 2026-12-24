<#
.SYNOPSIS
Set up Windows: apps, the shared Git settings, and WSL.

.DESCRIPTION
Shows a menu to install, update, switch or uninstall each one. Nothing is
selected at first, and nothing changes until you start it from the Review step.

.EXAMPLE
powershell -ExecutionPolicy Bypass -File setup.ps1
#>
[CmdletBinding()]
param()

$Esc = [char]27
$R = "$Esc[0m"; $B = "$Esc[1m"; $D = "$Esc[2m"
$Red = "$Esc[91m"; $Green = "$Esc[92m"; $Yellow = "$Esc[93m"
$Blue = "$Esc[94m"; $Magenta = "$Esc[95m"; $Cyan = "$Esc[96m"

# winget's exit codes: https://github.com/microsoft/winget-cli/blob/master/doc/windows/package-manager/winget/returnCodes.md
$WingetNoUpdate = -1978335189
$WingetRestart = -1978334967

# --- Tools -------------------------------------------------------------------

function Get-ToolList {
    param([string]$Root)
    # A dash means an empty field.
    $apps = Import-Csv -Path "$Root/scripts/tools.tsv" -Delimiter "`t" -Encoding UTF8 |
        Where-Object { $_.winget -ne '-' }
    foreach ($app in $apps) {
        Get-Tool -Step Apps -Id $app.id -Name $app.name -About $app.description -Package $app.winget
    }
    Get-Tool -Step Git -Id git-settings -Name 'Shared Git settings' `
        -About 'Aliases, safer pulls and ignore patterns; your own settings keep priority'
    Get-Tool -Step WSL -Id wsl -Name 'Ubuntu on WSL' `
        -About 'Linux inside Windows, where the rest of these dotfiles run'
}

function Get-Tool {
    param([string]$Step, [string]$Id, [string]$Name, [string]$About, [string]$Package)
    # State is new, ok, update, unknown or blocked. Choice is empty, latest,
    # uninstall or a version.
    [pscustomobject]@{
        Step = $Step; Id = $Id; Name = $Name; About = $About; Package = $Package
        State = 'new'; Installed = ''; Latest = ''; Versions = $null; Choice = ''; Failed = $false; Pending = $false
    }
}

# --- Detection ---------------------------------------------------------------

function Get-WingetList {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { return }
    $null | winget list --source winget --disable-interactivity 2>$null | ForEach-Object { $_ -split "`r" }
}

function Find-App {
    param($Tools, [string[]]$Lines)
    foreach ($tool in $Tools) {
        foreach ($line in $Lines) {
            $fields = @(-split $line)
            $at = [array]::IndexOf($fields, $tool.Package)
            if ($at -lt 0) { continue }
            $found = @($fields | Select-Object -Skip ($at + 1) | Where-Object { $_ -notin '<', '>' })
            if (-not $found) { continue }
            $tool.Installed = $found[0]
            $tool.Latest = $found[-1]
            $tool.State = if ($found.Count -gt 1) { 'update' } else { 'ok' }
            if ($found[0] -eq 'Unknown') {
                $tool.Installed = 'version unknown'
                $tool.State = 'unknown'
                if ($found.Count -eq 1) { $tool.Latest = '' }
            }
            break
        }
    }
}

function Get-WslDistribution {
    if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) { return }
    # Without this, WSL answers in UTF-16.
    $env:WSL_UTF8 = '1'
    $lines = wsl.exe --list --quiet 2>$null
    if ($LASTEXITCODE -ne 0) { return }
    $lines | ForEach-Object { ($_ -replace "`0", '').Trim() } |
        Where-Object { $_ -match '^[\w.-]+$' -and $_ -notlike 'docker-desktop*' }
}

function Find-Tool {
    param([string]$Root)
    $tools = @(Get-ToolList $Root)
    $lines = @(Get-WingetList)
    if ($lines -match '\sId\s') {
        Find-App ($tools | Where-Object Step -EQ Apps) $lines
    } else {
        $tools = @($tools | Where-Object Step -NE Apps)
        Write-Warning ('winget could not list your apps, so they are left out. Get App Installer from ' +
            'the Microsoft Store, run "winget list" once, then try again.')
    }

    $git = $tools | Where-Object Id -EQ git-settings
    if ($Root.StartsWith('\\')) {
        $git.State = 'blocked'
        $git.About = 'Clone this repository to a Windows folder to use them, and run setup.ps1 there'
    } elseif (Test-GitSetting $Root) {
        $git.State = 'ok'
        $git.Installed = 'yes'
    }

    $wsl = $tools | Where-Object Id -EQ wsl
    $names = @(Get-WslDistribution)
    if ($names) {
        $wsl.State = 'ok'
        $wsl.Installed = $names[0]
    }
    $tools
}

# --- Git settings ------------------------------------------------------------

function Get-GitConfigPath {
    # The places Git for Windows looks for .gitconfig, in its order.
    if ($env:GIT_CONFIG_GLOBAL) { return $env:GIT_CONFIG_GLOBAL }
    $folders = $env:HOME, "$env:HOMEDRIVE$env:HOMEPATH", $env:USERPROFILE
    $folder = $folders | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
    Join-Path $folder .gitconfig
}

function Get-SharedPath {
    param([string]$Root, [string]$Name)
    "$Root/git/$Name" -replace '\\', '/'
}

function Test-GitSetting {
    param([string]$Root)
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return $false }
    @(git config --global --get-all include.path) -contains (Get-SharedPath $Root config)
}

# Include the shared settings at the top, so the settings already there win.
function Add-GitSetting {
    param([string]$Root)
    $path = Get-GitConfigPath
    $block = "[include]`n`tpath = `"$(Get-SharedPath $Root config)`"`n" +
        "[core]`n`texcludesFile = `"$(Get-SharedPath $Root ignore)`"`n"
    [byte[]]$new = [Text.Encoding]::UTF8.GetBytes($block)
    if (Test-Path $path) {
        [byte[]]$old = [IO.File]::ReadAllBytes($path)
        # Git accepts a byte order mark only at the start.
        if ($old.Count -ge 3 -and $old[0] -eq 0xEF -and $old[1] -eq 0xBB -and $old[2] -eq 0xBF) {
            $old = @($old | Select-Object -Skip 3)
        }
        $new += $old
        Copy-Item $path "$path.backup" -Force
    }
    [IO.File]::WriteAllBytes($path, $new)
}

function Clear-GitSetting {
    param([string]$Root)
    git config --global --fixed-value --unset-all include.path (Get-SharedPath $Root config)
    git config --global --fixed-value --unset-all core.excludesFile (Get-SharedPath $Root ignore)
}

# --- Choices -----------------------------------------------------------------

function Get-Menu {
    param($Tools)
    $steps = @($Tools | Select-Object -ExpandProperty Step -Unique) + 'Review'
    @{
        Tools = @($Tools); Steps = $steps; Step = 0; Cursors = @(0) * $steps.Count
        Options = $null; OptionAt = 0; Current = $null; Message = ''; Done = ''
    }
}

function Get-StepTool {
    param($Menu)
    $name = $Menu.Steps[$Menu.Step]
    if ($name -eq 'Review') { @($Menu.Tools | Where-Object Choice) }
    else { @($Menu.Tools | Where-Object Step -EQ $name) }
}

# The shared settings need Git, either installed or selected.
function Test-NeedsGit {
    param($Menu, $Tool)
    if ($Tool.Id -ne 'git-settings') { return $false }
    $git = $Menu.Tools | Where-Object Id -EQ git-windows
    if (-not $git) { return -not (Get-Command git -ErrorAction SilentlyContinue) }
    $git.Choice -eq 'uninstall' -or (-not $git.Installed -and -not $git.Choice)
}

function Select-Choice {
    param($Menu, $Tool, [string]$Choice)
    $Tool.Choice = $Choice
    foreach ($other in $Menu.Tools) {
        if ($other.Choice -eq 'latest' -and (Test-NeedsGit $Menu $other)) {
            $other.Choice = ''
            $Menu.Message = "Also deselected $($other.Name), which needs Git."
        }
    }
}

function Select-Latest {
    param($Menu, $Tool)
    if ($Tool.State -eq 'blocked') { $Menu.Message = "$($Tool.About)."; return }
    if ($Tool.State -eq 'ok') { $Menu.Message = 'Already set up. Press o for more options.'; return }
    if ($Tool.State -eq 'unknown' -and -not $Tool.Latest) {
        $Menu.Message = "Could not check $($Tool.Name) for the latest version."
        return
    }
    if (Test-NeedsGit $Menu $Tool) {
        $Menu.Message = 'Select Git for Windows first, in the Apps step.'
        return
    }
    Select-Choice $Menu $Tool latest
}

# Leave out apps whose version is unknown, as they may be up to date already.
function Select-All {
    param($Menu)
    $tools = @(Get-StepTool $Menu | Where-Object { $_.State -in 'new', 'update' -and $_.Choice -ne 'uninstall' })
    $open = @($tools | Where-Object { -not $_.Choice -and -not (Test-NeedsGit $Menu $_) })
    if ($open) { foreach ($tool in $open) { Select-Latest $Menu $tool } }
    else { foreach ($tool in $tools) { Select-Choice $Menu $tool '' } }
}

function Get-AppVersion {
    param([string]$Package)
    $null | winget show --id $Package --exact --source winget --versions --disable-interactivity 2>$null |
        Where-Object { $_ -match '^\d' } | ForEach-Object { $_.Trim() } | Select-Object -First 12
}

function Get-Option {
    param([string]$Label, [string]$Choice, [string]$Note)
    [pscustomobject]@{ Label = $Label; Choice = $Choice; Note = $Note }
}

function Show-Option {
    param($Menu, $Tool)
    $Menu.Current = $Tool
    $Menu.OptionAt = 0
    $Menu.Options = @(
        if ($Tool.State -eq 'new') { Get-Option Install latest $Tool.Latest }
        if ($Tool.State -in 'update', 'unknown' -and $Tool.Latest) {
            Get-Option 'Update to latest' latest $Tool.Latest
        }
        if ($Tool.Package) { Get-Option 'Choose a version...' versions }
        if ($Tool.Installed) {
            switch ($Tool.Id) {
                windows-terminal {
                    $Menu.Message = 'You may be using it right now, so uninstall it from Windows Settings.'
                }
                wsl { $Menu.Message = "Removing it deletes your Linux files, so it can't be done here." }
                git-settings { Get-Option 'Remove from Git' uninstall }
                default { Get-Option Uninstall uninstall }
            }
        }
        Get-Option 'Leave as it is' ''
    )
}

function Show-Version {
    param($Menu)
    $tool = $Menu.Current
    if ($null -eq $tool.Versions) { $tool.Versions = @(Get-AppVersion $tool.Package) }
    $Menu.OptionAt = 0
    $Menu.Options = @(
        foreach ($version in $tool.Versions) {
            $note = if ($version -eq $tool.Installed) { 'installed' }
            Get-Option $version $version $note
        }
        Get-Option 'Leave as it is' ''
    )
    if (-not $tool.Versions) { $Menu.Message = 'winget could not list the versions.' }
}

function Invoke-OptionKey {
    param($Menu, [string]$Key)
    $count = $Menu.Options.Count
    switch ($Key) {
        up { $Menu.OptionAt = ($Menu.OptionAt + $count - 1) % $count }
        down { $Menu.OptionAt = ($Menu.OptionAt + 1) % $count }
        { $_ -in 'escape', 'left', 'q' } { $Menu.Options = $null }
        { $_ -in 'enter', 'space' } {
            $option = $Menu.Options[$Menu.OptionAt]
            if ($option.Choice -eq 'versions') { Show-Version $Menu; return }
            if ($option.Note -eq 'installed') {
                $Menu.Message = "$($option.Label) is already installed."
                return
            }
            $Menu.Options = $null
            if ($option.Choice -eq 'latest') { Select-Latest $Menu $Menu.Current }
            else { Select-Choice $Menu $Menu.Current $option.Choice }
        }
    }
}

# Change the menu for one key. Done becomes "start" or "quit" at the end.
function Invoke-MenuKey {
    param($Menu, [string]$Key)
    $Menu.Message = ''
    if ($Menu.Options) { Invoke-OptionKey $Menu $Key; return }
    if ($Key -in 'q', 'escape') { $Menu.Done = 'quit'; return }
    if ($Key -eq 'left') { if ($Menu.Step) { $Menu.Step-- }; return }

    $tools = @(Get-StepTool $Menu)
    if ($Menu.Steps[$Menu.Step] -eq 'Review') {
        # Uninstalling needs its own key.
        $removes = @($tools | Where-Object Choice -EQ uninstall)
        if ($Key -eq 'y' -or ($Key -eq 'enter' -and -not $removes)) { $Menu.Done = 'start' }
        return
    }
    $at = $Menu.Cursors[$Menu.Step]
    switch ($Key) {
        up { $Menu.Cursors[$Menu.Step] = ($at + $tools.Count - 1) % $tools.Count }
        down { $Menu.Cursors[$Menu.Step] = ($at + 1) % $tools.Count }
        { $_ -in 'enter', 'right' } { $Menu.Step++ }
        space {
            if ($tools[$at].Choice) { Select-Choice $Menu $tools[$at] '' } else { Select-Latest $Menu $tools[$at] }
        }
        o { Show-Option $Menu $tools[$at] }
        a { Select-All $Menu }
    }
}

# --- Drawing -----------------------------------------------------------------

function Get-ChoiceLabel {
    param($Tool)
    $color, $label, $shown = switch ($Tool.Choice) {
        uninstall { '97;41', $(if ($Tool.Package) { 'uninstall' } else { 'remove' }), '' }
        latest {
            if ($Tool.Installed) { '30;103', 'update', $Tool.Latest } else { '30;106', 'install', $Tool.Latest }
        }
        default { if ($Tool.Installed) { '30;104', 'switch', $_ } else { '30;106', 'install', $_ } }
    }
    "$Esc[${color}m $($label.PadRight(9)) $R $shown"
}

function Get-Status {
    param($Menu, $Tool)
    if ($Tool.Choice) { return Get-ChoiceLabel $Tool }
    if (Test-NeedsGit $Menu $Tool) { return "${D}needs Git for Windows$R" }
    switch ($Tool.State) {
        ok { "$Green√$R $D$(if ($Tool.Package) { 'latest' } else { 'set up' })$R" }
        update { "$Yellow↑ $($Tool.Latest)$R" }
        unknown { if ($Tool.Latest) { "$D$($Tool.Latest) available$R" } }
        blocked { "${D}not from this folder$R" }
        new { "${D}not installed$R" }
    }
}

function Get-StepLine {
    param($Menu)
    $tools = @(Get-StepTool $Menu)
    $at = $Menu.Cursors[$Menu.Step]
    "      $D$('Tool'.PadRight(28)) $('Installed'.PadRight(17)) Status$R"
    for ($k = 0; $k -lt $tools.Count; $k++) {
        $tool = $tools[$k]
        $installed = if ($tool.Installed) { $tool.Installed } else { '-' }
        if ($installed.Length -gt 16) { $installed = $installed.Substring(0, 15) + '…' }
        $mark, $color = if ($tool.Choice -eq 'uninstall') { "$Red×$R", $Red }
        elseif ($tool.Choice) { "$Green●$R", $Green }
        elseif ($tool.State -in 'ok', 'blocked') { ' ', '' }
        elseif (Test-NeedsGit $Menu $tool) { "$D·$R", '' }
        else { "$D○$R", '' }
        $pointer, $weight = if ($k -eq $at) { "$B$Cyan►$R", $B } else { ' ', '' }
        "  $pointer $mark $weight$color$($tool.Name.PadRight(28))$R $D$($installed.PadRight(17))$R " +
            (Get-Status $Menu $tool)
    }
    ''
    if ($Menu.Message) { "  $Yellow! $($Menu.Message)$R" } else { "  $Magenta│$R $($tools[$at].About)" }
    ''
    $count = @($Menu.Tools | Where-Object Choice).Count
    "  $B$Green$count selected$R    $D←$R back   ${D}space$R select   $B${Cyan}o$R options   " +
        "${D}a$R all   ${D}enter$R next   ${D}q$R quit"
}

function Get-OptionLine {
    param($Menu)
    $installed = if ($Menu.Current.Installed) { "installed: $($Menu.Current.Installed)" }
    "  $B$($Menu.Current.Name)$R  $D$installed$R"
    ''
    for ($k = 0; $k -lt $Menu.Options.Count; $k++) {
        $option = $Menu.Options[$k]
        $pointer, $weight = if ($k -eq $Menu.OptionAt) { "$B$Cyan►$R", $B } else { ' ', '' }
        "  $pointer $weight$($option.Label.PadRight(24))$R $D$($option.Note)$R"
    }
    ''
    if ($Menu.Message) { "  $Yellow! $($Menu.Message)$R" } else { '' }
    ''
    "  ${D}enter$R choose   ${D}esc$R back"
}

function Get-ReviewLine {
    param($Menu)
    $tools = @(Get-StepTool $Menu)
    if (-not $tools) {
        "  ${B}Nothing selected.$R"
        "  ${D}Go back to choose something, or press enter to leave.$R"
        ''
        "  $D←$R back   ${D}enter$R leave   ${D}q$R quit"
        return
    }
    foreach ($work in Get-Work $tools) {
        "    $($work.Name.PadRight(28)) $(Get-ChoiceLabel $work)"
    }
    ''
    if ($tools | Where-Object Choice -EQ uninstall) {
        "  $Yellow! Uninstalling can't be undone.$R"
        ''
        "  $D←$R back   $B${Red}y$R ${B}start$R   ${D}q$R quit"
    } else {
        "  $D←$R back   ${D}enter$R ${B}start$R   ${D}q$R quit"
    }
}

function Get-Screen {
    param($Menu, [int]$Height = 30)
    if ($Height -ge 26) {
        ''
        "  $Cyan╔╦╗╔═╗╔╦╗╔═╗╦╦  ╔═╗╔═╗$R"
        "  $Blue ║║║ ║ ║ ╠╣ ║║  ║╣ ╚═╗$R   ${B}Set up this machine$R"
        "  $Magenta═╩╝╚═╝ ╩ ╚  ╩╩═╝╚═╝╚═╝$R   ${D}Windows$R"
    }
    ''
    $bar = for ($k = 0; $k -lt $Menu.Steps.Count; $k++) {
        $name = $Menu.Steps[$k]
        if ($k -lt $Menu.Step) { "$Green√ $name$R" }
        elseif ($k -eq $Menu.Step) { "$B$Cyan● $name$R" }
        else { "$D○ $name$R" }
    }
    "  $($bar -join '  ')"
    ''
    if ($Menu.Options) { Get-OptionLine $Menu }
    elseif ($Menu.Steps[$Menu.Step] -eq 'Review') { Get-ReviewLine $Menu }
    else { Get-StepLine $Menu }
}

function Read-MenuKey {
    $key = [Console]::ReadKey($true)
    switch ($key.Key) {
        UpArrow { 'up' }
        DownArrow { 'down' }
        LeftArrow { 'left' }
        RightArrow { 'right' }
        Enter { 'enter' }
        Spacebar { 'space' }
        Escape { 'escape' }
        Backspace { 'left' }
        default { "$($key.KeyChar)".ToLowerInvariant() }
    }
}

function Show-Menu {
    param($Menu)
    # Use the alternate screen, hide the cursor and cut long lines.
    [Console]::Write("$Esc[?1049h$Esc[?25l$Esc[?7l")
    try {
        while (-not $Menu.Done) {
            $lines = @(Get-Screen $Menu ([Console]::WindowHeight))
            [Console]::Write("$Esc[H" + ($lines -join "$Esc[K`r`n") + "$Esc[K$Esc[J")
            Invoke-MenuKey $Menu (Read-MenuKey)
        }
    } finally {
        [Console]::Write("$Esc[?7h$Esc[?1049l$Esc[?25h")
    }
}

# --- Work --------------------------------------------------------------------

# Sort the choices. WSL can ask for a restart, and updating the terminal can
# close it, so they come last.
function Get-Work {
    param($Tools)
    $chosen = @($Tools | Where-Object Choice)
    $last = 'wsl', 'windows-terminal'
    $chosen | Where-Object { $_.Id -notin $last -and $_.Choice -ne 'uninstall' }
    $chosen | Where-Object Choice -EQ uninstall
    foreach ($id in $last) { $chosen | Where-Object { $_.Id -eq $id -and $_.Choice -ne 'uninstall' } }
}

function Invoke-App {
    param($Tool)
    $app = '--id', $Tool.Package, '--exact', '--source', 'winget'
    if ($Tool.Choice -eq 'uninstall') { winget uninstall @app }
    # --force also allows going back to an older version.
    elseif ($Tool.Choice -ne 'latest') { winget install @app --version $Tool.Choice --force }
    elseif ($Tool.Installed) { winget upgrade @app --include-unknown }
    else { winget install @app }
    $Tool.Failed = $LASTEXITCODE -notin 0, $WingetNoUpdate, $WingetRestart
    if ($LASTEXITCODE -eq $WingetRestart) { Write-Host "  ${Yellow}Restart Windows to finish.$R" }
    # Some uninstallers open a window, and winget doesn't wait for it.
    if ($Tool.Choice -eq 'uninstall' -and -not $Tool.Failed) {
        $Tool.Pending = $Tool.Package -in (-split (@(Get-WingetList) -join ' '))
    }
}

function Invoke-GitSetting {
    param($Tool, [string]$Root)
    # Find Git when it was installed a moment ago.
    $env:Path = $env:Path, [Environment]::GetEnvironmentVariable('Path', 'Machine'),
        [Environment]::GetEnvironmentVariable('Path', 'User') -join ';'
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Host '  Git was not found. Open a new window, then try again.'
        $Tool.Failed = $true
        return
    }
    $wanted = $Tool.Choice -ne 'uninstall'
    try {
        if (-not $wanted) { Clear-GitSetting $Root }
        elseif (-not (Test-GitSetting $Root)) { Add-GitSetting $Root }
    } catch { Write-Host "  $_" }
    $Tool.Failed = (Test-GitSetting $Root) -ne $wanted
    if ($wanted -and -not $Tool.Failed) {
        Write-Host "  $(Get-GitConfigPath) now includes $(Get-SharedPath $Root config)"
        Write-Host '  Keep this folder in place while you use them.'
    }
}

function Invoke-Wsl {
    param($Tool)
    wsl.exe --install --distribution Ubuntu --no-launch
    $Tool.Failed = $LASTEXITCODE -ne 0
    if ($Tool.Failed) {
        Write-Host '  Open PowerShell as administrator and run: wsl --install --distribution Ubuntu'
        return
    }
    Write-Host @"

  Restart Windows if it asks you to. Then open Ubuntu from the Start menu, create
  your Linux user, and run:

    sudo apt update && sudo apt install -y git python3 zsh
    git clone https://github.com/gbgabiola/dotfiles.git ~/.dotfiles
    cd ~/.dotfiles && bash install.sh && zsh scripts/bootstrap.zsh
"@
}

function Invoke-Work {
    param($Tools, [string]$Root)
    $work = @(Get-Work $Tools)
    $count = 0
    foreach ($tool in $work) {
        $removing = $tool.Choice -eq 'uninstall'
        $name = if ($removing) { "Uninstall $($tool.Name)" } else { $tool.Name }
        $count++
        Write-Host "`n  $B$(if ($removing) { $Red } else { $Cyan })[$count/$($work.Count)] $name$R"
        switch ($tool.Id) {
            git-settings { Invoke-GitSetting $tool $Root }
            wsl { Invoke-Wsl $tool }
            default { Invoke-App $tool }
        }
        if ($tool.Failed) { Write-Host "  $Red× $name failed$R" }
        elseif ($tool.Pending) {
            Write-Host "  $Yellow! $($tool.Name) is still installed. Finish in its own uninstall window.$R"
        }
        else { Write-Host "  $Green√ $($tool.Name) is $(if ($removing) { 'removed' } else { 'ready' })$R" }
    }
    $failed = @($work | Where-Object Failed)
    if ($failed) {
        Write-Host "`n  $B$Red$($failed.Count) failed:$R $($failed.Name -join ', ')"
        Write-Host '  The output above shows why. Run this again to retry.'
    } else {
        Write-Host "`n  $B$Green$($work.Count) finished.$R Open a new window to use the changes."
    }
}

function Invoke-Setup {
    param([string]$Root)
    $encoding = [Console]::OutputEncoding
    try {
        # winget answers in UTF-8, and the menu draws characters that need it.
        [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
        Write-Host "  $Cyan…$R Checking installed versions and updates"
        $menu = Get-Menu (Find-Tool $Root)
        Show-Menu $menu
        if ($menu.Done -eq 'quit' -or -not ($menu.Tools | Where-Object Choice)) {
            Write-Host 'Nothing was changed.'
            return
        }
        Invoke-Work $menu.Tools $Root
    } finally {
        [Console]::OutputEncoding = $encoding
        Remove-Item Env:WSL_UTF8 -ErrorAction SilentlyContinue
    }
}

# Tests load the functions above without starting the menu.
if ($MyInvocation.InvocationName -ne '.') {
    if ([Environment]::OSVersion.Platform -ne 'Win32NT') {
        Write-Host 'This script is for Windows. On Linux or macOS, run: bash install.sh'
        exit 1
    }
    if ([Console]::IsInputRedirected -or [Console]::IsOutputRedirected) {
        Write-Host 'The setup menu needs a terminal. Run this in Windows Terminal or PowerShell.'
        exit 1
    }
    Invoke-Setup $PSScriptRoot
}
