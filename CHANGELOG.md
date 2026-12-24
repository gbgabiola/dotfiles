# Changelog

## [1.7.0](https://github.com/gbgabiola/dotfiles/compare/v1.6.1...v1.7.0) (2026-12-24)


### Features

* **scripts:** offer setup options for the detected OS ([#51](https://github.com/gbgabiola/dotfiles/issues/51)) ([bc90a7a](https://github.com/gbgabiola/dotfiles/commit/bc90a7a3cf7dada618c7d9c2f06a88b5b4b73a19))
* support macOS and native Linux in the shell and installer ([#49](https://github.com/gbgabiola/dotfiles/issues/49)) ([01d8dc6](https://github.com/gbgabiola/dotfiles/commit/01d8dc6906f692a3e53ab452b0bc8e8a5a833cac))
* **windows:** add a native Windows setup ([#52](https://github.com/gbgabiola/dotfiles/issues/52)) ([3684445](https://github.com/gbgabiola/dotfiles/commit/3684445e122f466dec1dd50fe517458fedbe3747))


### Bug Fixes

* **scripts:** report winget results correctly ([#53](https://github.com/gbgabiola/dotfiles/issues/53)) ([862c004](https://github.com/gbgabiola/dotfiles/commit/862c0044d289af0398ea388af43d60f867f165c1))

## [1.6.1](https://github.com/gbgabiola/dotfiles/compare/v1.6.0...v1.6.1) (2026-12-23)


### Bug Fixes

* **scripts:** skip unknown versions when selecting all ([#47](https://github.com/gbgabiola/dotfiles/issues/47)) ([2af102c](https://github.com/gbgabiola/dotfiles/commit/2af102c02e21daa7125eba4a8e915d7869537783))

## [1.6.0](https://github.com/gbgabiola/dotfiles/compare/v1.5.0...v1.6.0) (2026-12-23)


### Features

* **scripts:** add an interactive setup menu ([#45](https://github.com/gbgabiola/dotfiles/issues/45)) ([308e38f](https://github.com/gbgabiola/dotfiles/commit/308e38f51ab727b799190f0c47dbcba800b8c2bd))

## [1.5.0](https://github.com/gbgabiola/dotfiles/compare/v1.4.0...v1.5.0) (2026-12-23)


### Features

* **scripts:** ask before installing or updating each tool ([#42](https://github.com/gbgabiola/dotfiles/issues/42)) ([52adf8f](https://github.com/gbgabiola/dotfiles/commit/52adf8fb87dd692eba8225809112def39c35337e))
* **scripts:** set up SSH keys and Git identities per organization ([#43](https://github.com/gbgabiola/dotfiles/issues/43)) ([0316317](https://github.com/gbgabiola/dotfiles/commit/0316317bb4f4de8788bca66a4146caef4e01d68e))

## [1.4.0](https://github.com/gbgabiola/dotfiles/compare/v1.3.0...v1.4.0) (2026-12-21)


### Features

* **zsh:** add a dotup alias to update from any directory ([#39](https://github.com/gbgabiola/dotfiles/issues/39)) ([6bb2afa](https://github.com/gbgabiola/dotfiles/commit/6bb2afaae9cdaddf424fb569574be91c5420456e))


### Bug Fixes

* **sync:** name the Git target and arguments in the help ([#40](https://github.com/gbgabiola/dotfiles/issues/40)) ([7e56dc2](https://github.com/gbgabiola/dotfiles/commit/7e56dc2b58ad08456fe169cd93c824140eb3f6de))


### Performance Improvements

* **zsh:** load nvm on first use ([#38](https://github.com/gbgabiola/dotfiles/issues/38)) ([ec28cdd](https://github.com/gbgabiola/dotfiles/commit/ec28cdd118e441918c7f333859b8763f46a18cfa))

## [1.3.0](https://github.com/gbgabiola/dotfiles/compare/v1.2.0...v1.3.0) (2026-12-21)


### Features

* **git:** add squash-merge defaults, a git main alias and a shortcuts reference ([#34](https://github.com/gbgabiola/dotfiles/issues/34)) ([be7ceea](https://github.com/gbgabiola/dotfiles/commit/be7ceea51944dc67904d64fa41a1fcce6341a675))


### Bug Fixes

* **vscode:** skip installed extensions and accept an uppercase Y ([#35](https://github.com/gbgabiola/dotfiles/issues/35)) ([8d9e7a4](https://github.com/gbgabiola/dotfiles/commit/8d9e7a4b53b825a2bb4980ec56c38064233c31e7))

## [1.2.0](https://github.com/gbgabiola/dotfiles/compare/v1.1.2...v1.2.0) (2026-12-21)


### Features

* **windows:** add a winget app list and Ubuntu tool notes ([#32](https://github.com/gbgabiola/dotfiles/issues/32)) ([5674809](https://github.com/gbgabiola/dotfiles/commit/56748094342c5279260ac57898fb47e4166d8478))

## [1.1.2](https://github.com/gbgabiola/dotfiles/compare/v1.1.1...v1.1.2) (2026-12-20)


### Bug Fixes

* **vscode:** match the extensions and snippets to the live setup ([#27](https://github.com/gbgabiola/dotfiles/issues/27)) ([1c2c3d4](https://github.com/gbgabiola/dotfiles/commit/1c2c3d49565a79d0a128d9992fe09ed71a6a749b))

## [1.1.1](https://github.com/gbgabiola/dotfiles/compare/v1.1.0...v1.1.1) (2026-12-20)


### Bug Fixes

* **wsl:** match the WSL references to the live setup ([#22](https://github.com/gbgabiola/dotfiles/issues/22)) ([6cee271](https://github.com/gbgabiola/dotfiles/commit/6cee271584c353330f06ec0686626b1ec1f89062))

## [1.1.0](https://github.com/gbgabiola/dotfiles/compare/v1.0.0...v1.1.0) (2026-12-19)


### Features

* **git:** manage shared Git settings from ~/.config/git ([#19](https://github.com/gbgabiola/dotfiles/issues/19)) ([82bdaf4](https://github.com/gbgabiola/dotfiles/commit/82bdaf435d3ce61d72aa9d5a1320f8a014ec54b0))


### Bug Fixes

* **git:** remove a test email from the shared configuration ([#21](https://github.com/gbgabiola/dotfiles/issues/21)) ([866d6ec](https://github.com/gbgabiola/dotfiles/commit/866d6ec0a76807a8fa5504bed9721980292e3858))

## 1.0.0 (2026-12-19)


### Features

* **zsh:** manage the oh-my-zsh configuration from ~/.config/zsh ([#16](https://github.com/gbgabiola/dotfiles/issues/16)) ([f8f635d](https://github.com/gbgabiola/dotfiles/commit/f8f635dc0b4f4c444f5180e330a6c254af49473a))
