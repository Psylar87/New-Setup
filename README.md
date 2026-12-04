# New Machine Setup

My apps and settings for setting up a Mac again—without Nix.

- **Homebrew** installs apps, command-line tools, and fonts.
- **chezmoi** keeps configuration files in this repository and restores them to the Mac.
- **Setup scripts** handle macOS preferences, the Dock, wallpaper, and backups.
- **Mackup** still backs up some app settings we haven't moved yet.

Run the commands below from the repository folder.

## Set up a new Mac

1. Install Apple's Command Line Tools if needed: `xcode-select --install`.
2. Clone this repository and open its folder in a terminal.
3. Run:

```sh
zsh scripts/setup.zsh
```

This installs software, restores configs, and changes macOS settings. It asks about
App Store apps, old Mackup backups, and Touch ID. Sign into the relevant accounts
first if you want to restore from the App Store or iCloud.

**Built for Apple Silicon Macs.** Review before using on another Mac. Oh My Zsh
and the configured Ruby version still need separate installation.

Afterward, restore your [personal settings](#personal-settings-stay-local) and reopen your apps.
This recreates the setup, not an exact system image or fixed software versions.

## Restore just the configs

```sh
brew install chezmoi python
zsh scripts/restore-configs.zsh
```

This saves a backup, replaces the configs managed by this repo, and checks the result.
Backups go in `~/.local/state/new-setup/backups/`. Other files, including local
personal settings, are left alone. The restore script doesn't install apps or push anything.

Configs are stored under `home/` and restored as **regular files, not symlinks**.
If you move the repository folder, rerun the restore command.

## Change a config

For example, edit Rex's config and apply the change:

```sh
chezmoi edit --apply ~/.config/rex/init.lua
```

This updates both the repository copy and the file the app uses.
Use `chezmoi diff` to preview differences and `chezmoi status` to see what changed.
Commit and push reviewed changes to save them on GitHub.

If you edit files under `home/` directly, run `chezmoi apply` afterward.
Unlike the restore script, ordinary chezmoi edits/apply do not create backup snapshots.

<details>
<summary>Add another config</summary>

Check the file for personal data and credentials first:

```sh
chezmoi add --secrets=error ~/.config/APP/config
chezmoi diff
```

For automatic backup, also add its path to `config/dotfiles.json`.
New files are never picked up automatically just because they are in the same folder.
Templates and encrypted files need manual editing/merging.

chezmoi filenames use `dot_` for a leading dot, `private_` for restrictive permissions,
and `.tmpl` for a template. **`private_` does not mean encrypted.**

</details>

## Personal settings stay local

These are kept on the Mac, **not in this public repository**:

- Git identity: `~/.gitconfig.local`, included by the managed `~/.gitconfig`.
- Zsh greeting/weather preferences: `~/.config/new-setup/local.zsh`.
- Fish greeting/weather preferences: `~/.config/new-setup/local.fish`.
- Wallpaper path/change state: `~/.local/state/new-setup/last_wallpaper_state.txt`.

Keep a separate private backup of these files, or recreate them on a new Mac.
Without a saved weather location, `weather` tells you how to set one.

**Git commit names/emails are public too.** Use your GitHub username and noreply
address for this repository. Removing information from today's files does not
remove it from old commits.

<details>
<summary>Set up personal settings on a new Mac</summary>

Set your normal Git identity:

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

Set the local shell files to mode `600` so only your user can read/write them.
Reopen the shell to load the settings.

For commits in this public repository, use a separate GitHub identity:

```sh
git config --local user.name "YOUR_GITHUB_USERNAME"
git config --local user.email "YOUR_GITHUB_NOREPLY_EMAIL"
```

Find your noreply address in GitHub's email settings. These last two commands only
affect this repository, not your other projects.

</details>

## Back up changes

To copy approved config changes from your Mac back into the repository:

```sh
zsh scripts/backup-configs.zsh
```

This **does not commit or push**. Review the changes before publishing them.

Remember: **restore = repo → Mac; backup = Mac → repo.**

**The full `scripts/backup.zsh` workflow is different:** it also updates software,
backs up wallpaper, runs Mackup, and **automatically commits and pushes on `main`**.
`AUTO_PUSH=false` stops the push, but it still updates software and creates a commit.

Checks stop publishing when they find possible secrets, local-only personal settings,
conflicting edits, or existing staged work. Templates need manual review.
These checks help, but **always review what you publish**.

<details>
<summary>Run or schedule the full backup</summary>

```sh
# Updates software and commits, but does not push:
AUTO_PUSH=false zsh scripts/backup.zsh
```

Example cron entry (not installed automatically):

```cron
# Every day at 13:00 in the machine's local timezone; commits and pushes by default.
0 13 * * * /bin/zsh /path/to/New-Setup/scripts/backup.zsh
```

Make sure cron can find Homebrew's `python3`. Other branches skip committing/pushing,
but still run the earlier update and backup steps.

</details>

## Why is Mackup still here?

Some app preferences and data do not have a replacement backup yet.
**Don't remove Mackup or disable it until that coverage is replaced.**

See [what has moved and what remains](docs/mackup-migration.md) or the
[full inventory](docs/mackup-inventory.json).
`LEGACY_MACKUP=false` skips Mackup during backup. Setup can recreate `~/.mackup.cfg`,
so review any custom Mackup settings first. Git safety checks do not control what
Mackup copies to its own storage.

## Rex

- **cmd+k:** clear the terminal.
- **ctrl+alt+s:** open the session picker.
- Choose **Reload Config** after restoring/editing. Set fonts and themes in Rex Settings.

## Checks and tests

```sh
python3 scripts/dotfiles.py audit
python3 scripts/dotfiles.py check
python3 -m unittest discover -s scripts/tests -v
```

`audit` checks the repo for configured secret/privacy risks. `check` compares the
Mac's managed configs with the repo. Tests use temporary homes/repositories; they
do not update your software or push changes.
