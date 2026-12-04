# New Machine Setup
> Note: For anyone suggesting to use Ansible, this setup works for my needs. I don't require all the options provided by Ansible, nor do I want to do the extra setup.

Steps to make a new machine easier to setup

## Sign into iCloud and enable documents to be synced.
## Clone this repo

## Run the script found in the script folder, or follow the manual process below.

From the repository root, run `zsh scripts/setup.zsh`. This installs applications,
optionally restores legacy Mackup settings, and restores reviewed configs with
chezmoi before applying the existing macOS customizations.

The backup script can still be scheduled as a cron job using its absolute path:
`/bin/zsh /path/to/New-Setup/scripts/backup.zsh`.
   
## Install HomeBrew
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

## Add brew to PATH for zsh
```
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zshrc
eval "$(/opt/homebrew/bin/brew shellenv)"
```

### Then pass in the Brewfile location...
```
brew bundle --file [clone location]/Brewfile
```

### ...or move to the directory first.
```
cd [clone location] && brew bundle
```

## Restore dotfiles with chezmoi

Reviewed text configs live under `home/`. `.chezmoiroot` keeps the Brewfiles,
wallpaper, documentation, and setup scripts out of your home directory.
chezmoi writes **regular files, not symlinks**.

For a configs-only restore, from the repository root:

```sh
brew install chezmoi python
zsh scripts/restore-configs.zsh
```

The restore command backs up existing managed files and the local chezmoi config
under `~/.local/state/new-setup/backups/`, points chezmoi at this checkout, applies
the reviewed configs, and verifies the result. Symlinks are backed up with both
their link targets and a separate contents copy. Unmanaged files are left alone.
It does not install applications, run chezmoi setup hooks, or commit/push changes.
After moving this checkout, rerun the restore command to update chezmoi's source path.

### Daily edits and previews

```sh
chezmoi edit --apply ~/.config/rex/init.lua
chezmoi diff
chezmoi status
```

`chezmoi edit --apply` edits the repository source and applies it to the live file.
When editing source files directly, use `chezmoi diff` and `chezmoi apply` afterward.
Commit and push repository changes to preserve them in Git.

The source names encode metadata: `dot_` represents a leading dot, `private_`
preserves restrictive permissions, and `.tmpl` marks a template. `private_` is
**not encryption**. Home-directory paths in shell configs are templated for restore
on another account. macOS application-support files are skipped on other platforms.

### Machine-local personal settings

Personal values are deliberately **not restored from this public repository**:

- Git identity: `~/.gitconfig.local`, included by the managed `~/.gitconfig`.
- Zsh greeting/weather preferences: `~/.config/new-setup/local.zsh`.
- Fish greeting/weather preferences: `~/.config/new-setup/local.fish`.
- Wallpaper path/change state: `~/.local/state/new-setup/last_wallpaper_state.txt`.

These paths are excluded from chezmoi and Git capture. Keep a separate private
backup if you want them available on a new machine. Configure a new machine with:

```sh
git config --file ~/.gitconfig.local user.name "Your Name"
git config --file ~/.gitconfig.local user.email "you@example.com"
mkdir -p ~/.config/new-setup
chmod 700 ~/.config/new-setup
```

In `local.zsh`, set `export DOTFILES_GREETING='Hello'` and
`export DOTFILES_WEATHER_LOCATION='YourCity,YourRegion'`.
In `local.fish`, use `set -gx DOTFILES_GREETING 'Hello'` and
`set -gx DOTFILES_WEATHER_LOCATION 'YourCity,YourRegion'`.
Set these files and `~/.gitconfig.local` to mode `600`. Without a local location,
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

### Backup integration

```sh
# Capture configs only; no application updates, Git commit, or push:
zsh scripts/backup-configs.zsh

# Existing full scheduled workflow: updates, wallpaper, configs, legacy backup, Git:
AUTO_PUSH=false zsh scripts/backup.zsh
```

The full backup retains its existing automatic commit/push behavior
(`AUTO_PUSH=true` by default); `AUTO_PUSH=false` disables pushing, not committing.
It captures only already-managed configs approved in `config/dotfiles.json`.
New files must first be reviewed, explicitly added with chezmoi, and allowlisted.
Unmanaged credential files are never swept up by recursive capture.

Templates/encrypted files are not flattened into plaintext by automatic capture.
If a live template differs from the source, backup stops for manual edit/merge.
Unapplied edits to a tracked source file also stop capture rather than being overwritten.
Possible secrets stop capture before Git commit/push; detection is a safeguard,
not a guarantee, so review changes before publishing. Existing staged user work
also prevents the script from making an automatic commit.
Privacy checks reject inline Git identity, literal weather locations, and
accidentally copied local-preference files before capture/publication.

### Legacy application settings

Mackup is **not retired yet**. The existing iCloud backup and `~/.mackup.cfg` are
unchanged. Setup optionally restores legacy settings before chezmoi, and the
backup script retains Mackup's copy-based backup until remaining app settings,
preferences, and sensitive data have replacement coverage.

See [migration coverage and remaining work](docs/mackup-migration.md) and
[the path-by-path inventory](docs/mackup-inventory.json).
`LEGACY_MACKUP=false` skips the legacy backup step; do not disable it until the
remaining coverage is accounted for. The old link-uninstall workaround is no longer used.

### Rex

Rex's source is `home/dot_config/rex/init.lua`. Choose **Reload Config** in Rex
after restoring or editing. `cmd+k` clears the terminal, and `ctrl+alt+s` opens the
session picker. Font and theme settings remain manual in Rex Settings.

### Tests

```sh
python3 -m unittest discover -s scripts/tests -v
```

Tests use isolated homes/repositories. Full-backup tests stub app/package commands
and never push; they do not run your actual system setup or scheduled backup.
