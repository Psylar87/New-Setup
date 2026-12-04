# New Machine Setup

My macOS setup, application list, and dotfiles in one Git repository.
**Homebrew installs software, chezmoi restores text configs, and shell scripts
apply macOS customizations. No Nix or Ansible is required.**

This is a repeatable setup workflow, not a complete system image: Homebrew generally
installs currently available package versions, and some application settings still
use the legacy Mackup backup.

## What manages what

| Component | Responsibility |
| --- | --- |
| `Brewfile` | Homebrew packages, applications, and fonts |
| `Brewfile.mas` | Optional Mac App Store applications |
| `home/` + chezmoi | Reviewed shell, Git, terminal, editor, theme, and CLI configs |
| `scripts/setup.zsh` | Installation, config restore, macOS defaults, Dock, wallpaper, and optional Touch ID setup |
| `scripts/backup.zsh` | Package updates/exports, wallpaper backup, config capture, legacy Mackup backup, and Git automation |
| Machine-local files | Personal identity, greeting, weather location, and wallpaper path state |
| Mackup | Remaining application preferences and data not yet migrated |

### Repository layout

```text
New-Setup/
├── .chezmoiroot               # Makes home/ the chezmoi source-state root
├── Brewfile
├── Brewfile.mas
├── Desktop.png               # Backed-up wallpaper
├── config/dotfiles.json       # Allowlist for unattended config capture
├── docs/                     # Mackup inventory and migration coverage
├── home/                     # Version-controlled chezmoi source files
└── scripts/
    ├── setup.zsh
    ├── restore-configs.zsh
    ├── backup-configs.zsh
    ├── backup.zsh
    ├── dotfiles.py            # Restore, capture, verification, and safety checks
    ├── inventory-mackup.py
    └── tests/
```

## Set up a Mac

This setup is intended for macOS and currently contains Apple Silicon Homebrew
paths. Review the scripts and configs before using them on another machine,
especially an Intel Mac. Some shell dependencies, including Oh My Zsh and the
configured Ruby version, still need separate installation.

1. Install Git/Xcode Command Line Tools if needed with `xcode-select --install`.
2. Clone this repository and open its root directory.
3. Sign into the Mac App Store if restoring App Store applications. Sign into
   iCloud and let backups download if using the legacy iCloud Mackup backup.
4. Run:

```sh
zsh scripts/setup.zsh
```

The script installs Homebrew if missing, installs the Brewfile, asks about App Store
apps and legacy Mackup restore, restores chezmoi configs, and applies the existing
macOS/Dock/wallpaper customizations. It may restart Finder/Dock and asks before
configuring Touch ID for sudo. **This is not a configs-only command.**

After setup, configure or privately restore the [machine-local settings](#machine-local-personal-settings)
and reopen affected applications/shells.

To install software without applying configs or macOS settings, use
`brew bundle --file Brewfile` from the repository root. The separate App Store list
is installed with `brew bundle --file Brewfile.mas`.

## Restore dotfiles with chezmoi

Reviewed text configs live under `home/`. `.chezmoiroot` keeps the Brewfiles,
wallpaper, documentation, and setup scripts out of your home directory.
chezmoi writes **regular files, not symlinks**.

For a configs-only restore, from the repository root:

```sh
brew install chezmoi python
zsh scripts/restore-configs.zsh
```

The restore command:

1. Backs up existing managed files and the local chezmoi config under
   `~/.local/state/new-setup/backups/`.
2. Points chezmoi at this checkout.
3. Overwrites managed targets with the repository version, then verifies the result.

Symlinks are backed up with both their link targets and a separate contents copy.
Unmanaged files, including machine-local preferences, are left alone.
Restore does not install applications, run chezmoi setup hooks, or commit/push changes.
After moving this checkout, rerun the restore command to update chezmoi's source path.

To preview a checkout before restoring, run `chezmoi --source "$PWD" diff` from
the repository root. After initialization, plain `chezmoi` commands use this checkout.

## Daily edits and previews

```sh
chezmoi edit --apply ~/.config/rex/init.lua
chezmoi diff
chezmoi status
```

`chezmoi edit --apply` edits the repository source and applies it to the live file.
When editing source files directly, use `chezmoi diff` and `chezmoi apply` afterward.
These normal chezmoi commands do not create the restore wrapper's backup snapshots.
Commit and push reviewed repository changes to preserve them in Git.

The source names encode metadata: `dot_` represents a leading dot, `private_`
preserves restrictive permissions, and `.tmpl` marks a template. `private_` is
**not encryption**. Home-directory paths in shell configs are templated for restore
on another account. macOS application-support files are skipped on other platforms.

### Add another config

Review it for personal data and credentials before importing it:

```sh
chezmoi add --secrets=error ~/.config/APP/config
chezmoi diff
```

For automatic capture, also add its exact target path or an intentionally scoped
directory to `config/dotfiles.json`. Capture only considers already-managed files;
it does not discover every new file in an allowlisted directory. Templates and
encrypted files require manual edit/merge rather than automatic plaintext capture.

## Machine-local personal settings

Personal values are deliberately **not restored from this public repository**:

- Git identity: `~/.gitconfig.local`, included by the managed `~/.gitconfig`.
- Zsh greeting/weather preferences: `~/.config/new-setup/local.zsh`.
- Fish greeting/weather preferences: `~/.config/new-setup/local.fish`.
- Wallpaper path/change state: `~/.local/state/new-setup/last_wallpaper_state.txt`.

These paths are excluded from chezmoi and Git capture. Keep a separate private
backup if you want them available on a new machine. Configure a new machine with:

```sh
umask 077
git config --file ~/.gitconfig.local user.name "Your Name"
git config --file ~/.gitconfig.local user.email "you@example.com"
chmod 600 ~/.gitconfig.local
mkdir -p ~/.config/new-setup
chmod 700 ~/.config/new-setup
```

Create `~/.config/new-setup/local.zsh` with your own values:

```sh
export DOTFILES_GREETING='Hello'
export DOTFILES_WEATHER_LOCATION='YourCity,YourRegion'
```

For Fish, create `~/.config/new-setup/local.fish`:

```fish
set -gx DOTFILES_GREETING 'Hello'
set -gx DOTFILES_WEATHER_LOCATION 'YourCity,YourRegion'
```

Set the local shell files to mode `600`. Reopen the shell to load them.
Without a local greeting, the default is `Hello`; without a local location,
`weather` explains how to configure it rather than guessing your location.

Git commit metadata is public independently of config files. For this public
repository, configure a repository-local username and GitHub noreply email:

```sh
git config --local user.name "YOUR_GITHUB_USERNAME"
git config --local user.email "YOUR_GITHUB_NOREPLY_EMAIL"
```

Use the noreply address shown in GitHub's email settings. This does not change
your machine-local identity for other repositories. Deleting personal values from
the current files does **not** erase previously published commits.

## Backups and automatic publishing

```sh
# Capture configs only; no application updates, Git commit, or push:
zsh scripts/backup-configs.zsh

# Full workflow; still updates packages and creates a commit, but does not push:
AUTO_PUSH=false zsh scripts/backup.zsh
```

**The full backup script automatically commits and pushes on `main` by default.**
`AUTO_PUSH=false` disables pushing, **not committing**. Config-only capture neither
commits nor pushes and is the appropriate command when you want to review changes first.

The full script updates Homebrew packages/casks and Spicetify, exports the Brewfiles,
backs up changed wallpaper, runs the optional legacy Mackup backup, and captures
approved chezmoi configs. It then stages managed repository paths and commits/pushes
changes on `main` when an upstream is available. Another branch skips commit/push,
not the earlier update/capture steps.

The source of truth has two directions:

- **Restore:** repository → live files.
- **Capture:** live files → repository. Backup never runs `chezmoi apply`.

New files must first be reviewed, explicitly added with chezmoi, and allowlisted.
Unmanaged credential files are not swept up by recursive config capture.

Templates/encrypted files are not flattened into plaintext by automatic capture.
If a live template differs from the source, backup stops for manual edit/merge.
Unapplied edits to a tracked source file also stop capture rather than being overwritten.
Possible secrets stop capture before Git commit/push; detection is a safeguard,
not a guarantee, so review changes before publishing. Existing staged user work
also prevents the script from making an automatic commit.
Privacy checks reject inline Git identity, literal weather locations, and
accidentally copied local-preference files before capture/publication.

The wallpaper image remains in `Desktop.png`; its original path and change state
stay local. Logs, pre-restore backups, and local preferences are not Git backup targets.

To schedule the existing full workflow, use its absolute path, for example:

```cron
# Every day at 13:00 in the machine's local timezone; commits and pushes by default.
0 13 * * * /bin/zsh /path/to/New-Setup/scripts/backup.zsh
```

This is an example, not a schedule installed by the restore command. If cron uses a
limited `PATH`, make the Homebrew `python3` executable available there as well.

## Remaining Mackup coverage

Mackup is **not retired yet**. Setup optionally restores legacy settings before
chezmoi and can recreate `~/.mackup.cfg` for the selected storage backend; review any
existing custom Mackup configuration before choosing that option. Scheduled backup
uses the existing Mackup configuration and retains its copy-based backup until
remaining app settings, preferences, and sensitive data have replacement coverage.

See [migration coverage and remaining work](docs/mackup-migration.md) and
[the path-by-path inventory](docs/mackup-inventory.json).
`LEGACY_MACKUP=false` skips the legacy backup step; do not disable it until the
remaining coverage is accounted for. The old link-uninstall workaround is no longer used.
The chezmoi/Git safeguards do not change what Mackup copies to its configured storage.

## Rex

Rex's source is `home/dot_config/rex/init.lua`. Choose **Reload Config** in Rex
after restoring or editing. `cmd+k` clears the terminal, and `ctrl+alt+s` opens the
session picker. Font and theme settings remain manual in Rex Settings.

## Checks and tests

```sh
python3 scripts/dotfiles.py audit
python3 scripts/dotfiles.py check
python3 -m unittest discover -s scripts/tests -v
```

`audit` checks repository source files for the configured secret/privacy risks.
`check` verifies live managed files against the repository. Neither command runs
the full backup script or publishes changes.

Tests use isolated homes/repositories. Full-backup tests stub app/package commands
and never push; they do not run your actual system setup or scheduled backup.
Coverage includes restore snapshots, regular-file deployment, local preference
preservation, source-edit protection, privacy/secret rejection, weather helpers,
and backup commit/staging behavior.
