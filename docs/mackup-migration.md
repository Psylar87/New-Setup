# Mackup → chezmoi migration

## Current coverage

`mackup-inventory.json` records every path reported by Mackup's dry-run backup,
with a disposition for each. It contains paths and classifications, not settings
values. Refresh it without modifying application files:

```sh
python3 scripts/inventory-mackup.py --output docs/mackup-inventory.json
```

Reviewed text configs are now in `home/`, using chezmoi's filename attributes.
These include shells, Git, terminal apps, editors, themes, and selected CLI configs.
`config/dotfiles.json` is the allowlist for unattended capture. Existing private
file permissions are represented by chezmoi's `private_` attributes; **private_
does not encrypt contents or make a Git repository private**.

Rex, zellij, the Neovim lockfile, the manpager script, Nushell helper scripts, and
Yazi flavor files were included even where Mackup did not cover them. Machine home
paths in shell configs and the zellij generated-file comment are templates.
Other existing assumptions, including Apple Silicon Homebrew paths and installed
shell/editor plugins, are unchanged.

## Why Mackup is still present

This is deliberately a staged migration, not a claim of full replacement.
macOS preference plists, large application-support folders, workflow directories,
account data, and unreviewed configs still need app-specific review. They are not
blindly copied into Git or symlinked. The setup script retains optional legacy
restore; the backup script retains legacy Mackup backup by default. The obsolete
link-uninstall step has been removed: the installed Mackup's backup command copies
files rather than installing links.

Legacy Mackup still follows the existing `~/.mackup.cfg` and its iCloud destination,
including its existing treatment of potentially sensitive data. This migration
does not change or delete those backups. Disabling it prematurely would leave the
inventory's legacy/partial entries without equivalent backup coverage.

## Explicit exclusions and remaining work

- SSH and GnuPG configuration, Docker account configuration, Exercism account data,
  OpenCode authentication, and account/connection stores are not imported into Git.
  Use a password manager or reviewed encryption before migrating sensitive data.
- Claude/OpenCode configs and generated skills remain in legacy coverage pending review.
- Fish's `fish_variables` remains local/legacy: it mixes persistent preferences,
  machine paths, and generated state. Reviewed config/functions/plugins are migrated.
- Karabiner's main configuration is migrated, not its automatic-backup directory.
- Neovim config and its lockfile are migrated, not its nested Git checkout,
  screenshots, caches, or unrelated project files.
- Only Warp themes are imported, not arbitrary future contents of `.warp`.
- Binary Yazi flavor preview images, `.DS_Store`, caches, logs, history, and nested
  `.git` directories are excluded.
- kitty already references a missing `current-theme.conf`; this migration preserves
  that config but cannot recover the missing theme.
- The empty lazygit configuration and empty iTerm dynamic-profile/snippet directories
  have no meaningful settings to import.
- Existing shell dependencies such as Oh My Zsh and the configured Ruby version must
  still be installed separately. No shell config was rewritten to hide missing dependencies.
- Git identity is preserved in the machine-local `~/.gitconfig.local` include, not
  in source control. Greeting/weather preferences live in local shell files under
  `~/.config/new-setup/`; wallpaper path state lives under `~/.local/state/new-setup/`.
  These need a separate private backup. Git author metadata is a separate privacy
  setting; this checkout uses repository-local GitHub username/noreply authorship.
  Previously published personal values still exist in history.

## Retiring Mackup

Before removing Mackup from the Brewfile, setup, or scheduled backup:

1. Review every `legacy`, `partial`, and `excluded-from-git` inventory entry.
2. Give required settings an explicit chezmoi file, supported export/import,
   password-manager recovery method, or separate backup.
3. Test restore on a separate home/account and verify that required coverage matches.
4. Keep the old iCloud backup until the replacement has been verified.

`LEGACY_MACKUP=false` skips only the legacy step in the backup script; it is not a
declaration that migration is complete.
