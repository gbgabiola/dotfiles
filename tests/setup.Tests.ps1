# Pester 5 tests for setup.ps1, with stand-ins for winget and WSL.

BeforeAll {
    $root = Split-Path $PSScriptRoot
    . "$root/setup.ps1"

    # Record calls, and answer with Answer and Code.
    $global:Calls = [Collections.Generic.List[string]]::new()
    function global:winget {
        $global:Calls.Add("winget $args")
        $global:LASTEXITCODE = $global:Code
        $global:Answer
    }
    function global:wsl.exe {
        $global:Calls.Add("wsl $args")
        $global:LASTEXITCODE = $global:Code
        $global:Answer
    }

    function Get-TestMenu {
        param([hashtable]$States = @{})
        $tools = @(Get-ToolList $root)
        foreach ($id in $States.Keys) {
            $tool = $tools | Where-Object Id -EQ $id
            $tool.State, $tool.Installed, $tool.Latest = $States[$id]
        }
        Get-Menu $tools
    }

    function Send-Key {
        param($Menu, [string[]]$Keys)
        foreach ($key in $Keys) { Invoke-MenuKey $Menu $key }
        (Get-Screen $Menu) -join "`n" -replace "$([char]27)\[[0-9;?]*m", ''
    }

    function Get-TestTool { param($Menu, [string]$Id) $Menu.Tools | Where-Object Id -EQ $Id }
}

AfterAll {
    Remove-Item Function:\winget, Function:\wsl.exe
    Remove-Variable Calls, Answer, Code -Scope Global -ErrorAction SilentlyContinue
}

Describe 'setup.ps1' {
    BeforeEach {
        $global:Calls.Clear()
        $global:Answer = @()
        $global:Code = 0
    }

    Context 'Detection' {
        It 'lists the winget apps, the Git settings and WSL' {
            $tools = @(Get-ToolList $root)
            $tools.Id | Should -Contain 'git-windows'
            $tools.Id | Should -Not -Contain 'iterm2'
            $tools[-2, -1].Id | Should -Be 'git-settings', 'wsl'
        }

        It 'reads installed versions and updates from winget' {
            $tools = 'Git.Git', '7zip.7zip', 'Sub.Text', 'A.B' | ForEach-Object { Get-Tool -Id $_ -Package $_ }
            Find-App $tools @(
                'Name           Id         Version  Available'
                'Git            Git.Git    2.50.0   2.51.0'
                '7-Zip 26 (x64) 7zip.7zip  < 26.06'
                'Sublime Text   Sub.Text   Unknown  4.0.0')
            $tools.State | Should -Be 'update', 'ok', 'unknown', 'new'
            $tools.Installed | Should -Be '2.50.0', '26.06', 'version unknown', ''
            $tools.Latest | Should -Be '2.51.0', '26.06', '4.0.0', ''
        }

        It 'leaves the apps out when winget has no answer' {
            $tools = Find-Tool $root 3>$null
            $tools.Id | Should -Be 'git-settings', 'wsl'
        }

        It 'finds Linux distributions, but not Docker or help text' {
            $global:Answer = "U`0b`0u`0n`0t`0u`0", 'docker-desktop', '', 'Usage: wsl.exe [Argument]'
            Get-WslDistribution | Should -Be 'Ubuntu'
            $global:Code = -1
            Get-WslDistribution | Should -BeNullOrEmpty
        }
    }

    Context 'Menu' {
        It 'selects nothing at first' {
            $menu = Get-TestMenu
            Send-Key $menu | Should -Match '0 selected'
            Send-Key $menu enter, enter, enter | Should -Match 'Nothing selected'
        }

        It 'selects, updates and clears an app' {
            $menu = Get-TestMenu @{ 'git-windows' = 'update', '2.50.0', '2.51.0' }
            Send-Key $menu down, space | Should -Match 'Git for Windows +2\.50\.0 +update +2\.51\.0'
            Send-Key $menu space | Should -Match '0 selected'
        }

        It 'selects everything except apps that may be up to date' {
            $menu = Get-TestMenu @{
                'git-windows' = 'ok', '2.51.0', '2.51.0'; 'sublime-text' = 'unknown', 'version unknown', '4.0' }
            Send-Key $menu a | Should -Match '8 selected'
            (Get-TestTool $menu sublime-text).Choice | Should -Be ''
            Send-Key $menu a | Should -Match '0 selected'
        }

        It 'needs Git before the shared settings' {
            $menu = Get-TestMenu
            Send-Key $menu enter, space | Should -Match 'Select Git for Windows first'
            Send-Key $menu left, down, space, enter, space | Should -Match '2 selected'
            Send-Key $menu left, space | Should -Match 'Also deselected Shared Git settings'
        }

        It 'offers versions and marks the installed one' {
            $global:Answer = 'Found Git [Git.Git]', 'Version', '-------', '2.51.0', '2.50.0'
            $menu = Get-TestMenu @{ 'git-windows' = 'ok', '2.51.0', '2.51.0' }
            Send-Key $menu down, o, enter | Should -Match '2\.51\.0 +installed'
            Send-Key $menu enter | Should -Match 'already installed'
            Send-Key $menu down, enter | Should -Match 'switch +2\.50\.0'
        }

        It 'asks for y before uninstalling' {
            $menu = Get-TestMenu @{ vlc = 'ok', '3.0', '3.0' }
            $screen = Send-Key $menu up, o, down, enter, enter, enter, enter
            $screen | Should -Match 'VLC +uninstall'
            Send-Key $menu enter | Should -Match "can't be undone"
            $menu.Done | Should -Be ''
            $null = Send-Key $menu y
            $menu.Done | Should -Be 'start'
        }

        It 'never offers to uninstall the terminal or WSL' {
            $menu = Get-TestMenu @{ 'windows-terminal' = 'ok', '1.0', '1.0'; wsl = 'ok', 'Ubuntu', '' }
            Send-Key $menu o | Should -Not -MatchExactly ' Uninstall '
            Send-Key $menu escape, enter, enter, o | Should -Match 'deletes your Linux files'
        }

        It 'fits a small window' {
            (Get-Screen (Get-TestMenu) 24).Count | Should -BeLessOrEqual 24
        }
    }

    Context 'Work' {
        It 'runs winget for each choice, with WSL and the terminal last' {
            $menu = Get-TestMenu @{ chrome = 'update', '1', '2'; postman = 'ok', '2', '2'; vlc = 'ok', '3', '3' }
            foreach ($choice in @{
                'windows-terminal' = 'latest'; chrome = 'latest'; '7zip' = 'latest'; postman = '1.5'
                vlc = 'uninstall'; wsl = 'latest' }.GetEnumerator()) {
                (Get-TestTool $menu $choice.Key).Choice = $choice.Value
            }
            Invoke-Work $menu.Tools $root 6>$null
            $app = '--exact --source winget'
            $global:Calls | Should -Be @(
                "winget upgrade --id Google.Chrome $app --include-unknown"
                "winget install --id Postman.Postman $app --version 1.5 --force"
                "winget install --id 7zip.7zip $app"
                "winget uninstall --id VideoLAN.VLC $app"
                'winget list --source winget --disable-interactivity'
                'wsl --install --distribution Ubuntu --no-launch'
                "winget install --id Microsoft.WindowsTerminal $app")
        }

        It 'says when an app still needs its own uninstall window' {
            $menu = Get-TestMenu @{ vlc = 'ok', '3.0', '3.0' }
            (Get-TestTool $menu vlc).Choice = 'uninstall'
            Invoke-Work $menu.Tools $root 6>&1 | Out-String | Should -Match 'VLC is removed'
            $global:Answer = 'Name Id Version', 'VLC media player VideoLAN.VLC 3.0'
            $output = Invoke-Work $menu.Tools $root 6>&1 | Out-String
            $output | Should -Match 'still installed'
            $output | Should -Not -Match 'is removed'
        }

        It 'reports failures, but not an app that is already up to date' {
            $menu = Get-TestMenu
            $tool = Get-TestTool $menu chrome
            $tool.Choice = 'latest'
            foreach ($case in @(1, $true), @($WingetNoUpdate, $false), @($WingetRestart, $false)) {
                $global:Code = $case[0]
                $output = Invoke-Work $menu.Tools $root 6>&1 | Out-String
                $tool.Failed | Should -Be $case[1]
                $output -match 'failed' | Should -Be $case[1]
            }
        }
    }

    Context 'Git settings' {
        BeforeEach {
            $env:GIT_CONFIG_GLOBAL = Join-Path $TestDrive "$([guid]::NewGuid()).gitconfig"
            $folder = Join-Path $TestDrive 'dot files'
            Copy-Item "$root/git" "$folder/git" -Recurse -Force
            $tool = Get-Tool -Id git-settings
        }
        AfterEach { Remove-Item Env:GIT_CONFIG_GLOBAL }

        It 'includes the shared settings and removes them again' {
            [IO.File]::WriteAllText($env:GIT_CONFIG_GLOBAL, "[user]`n`tname = Test`n")
            $tool.Choice = 'latest'
            Invoke-GitSetting $tool $folder 6>$null
            Invoke-GitSetting $tool $folder 6>$null
            $tool.Failed | Should -BeFalse
            @(git config --global --get-all include.path).Count | Should -Be 1
            git config --global --includes alias.co | Should -Be 'checkout'
            git config --global user.name | Should -Be 'Test'

            $tool.Choice = 'uninstall'
            Invoke-GitSetting $tool $folder 6>$null
            $tool.Failed | Should -BeFalse
            [IO.File]::ReadAllText($env:GIT_CONFIG_GLOBAL) | Should -Be "[user]`n`tname = Test`n"
        }

        It 'lets the settings that were already there win' {
            $bom = [Text.UTF8Encoding]::new($true)
            [IO.File]::WriteAllText($env:GIT_CONFIG_GLOBAL,
                "[pull]`n`tff = false`n[core]`n`texcludesFile = mine`n", $bom)
            $tool.Choice = 'latest'
            Invoke-GitSetting $tool $folder 6>$null
            git config --global --includes pull.ff | Should -Be 'false'
            git config --global --includes core.excludesFile | Should -Be 'mine'
            Test-Path "$env:GIT_CONFIG_GLOBAL.backup" | Should -BeTrue
        }

        It 'creates the file when there is none' {
            $tool.Choice = 'latest'
            Invoke-GitSetting $tool $folder 6>$null
            git config --global --includes fetch.prune | Should -Be 'true'
        }
    }
}
