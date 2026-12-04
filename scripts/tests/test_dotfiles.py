#!/usr/bin/env python3
"""Integration tests use isolated homes and Git repositories, never live configs."""

import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which("chezmoi"), "chezmoi is required")
class DotfilesTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="dotfiles-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "repo"
        self.home = Path(self.temporary.name) / "user"
        self.root.mkdir()
        self.home.mkdir()
        environment = mock.patch.dict(os.environ, {"HOME": str(self.home)})
        environment.start()
        self.addCleanup(environment.stop)
        (self.root / ".chezmoiroot").write_text("home\n")
        (self.root / "home/dot_config/rex").mkdir(parents=True)
        self.source = self.root / "home/dot_config/rex/init.lua"
        self.source.write_text("-- original\n")
        shutil.copy2(ROOT / "home/.chezmoi.toml.tmpl", self.root / "home/.chezmoi.toml.tmpl")
        (self.root / "config").mkdir()
        (self.root / "config/dotfiles.json").write_text(json.dumps({
            "files": [".config/rex/init.lua", ".zprofile"],
            "directories": [],
        }))
        spec = importlib.util.spec_from_file_location("dotfiles", ROOT / "scripts/dotfiles.py")
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.module.ROOT = self.root
        self.module.HOME = self.home
        self.module.POLICY = self.root / "config/dotfiles.json"
        self.module.STATE = self.home / ".local/state/new-setup"
        self.target = self.home / ".config/rex/init.lua"
        self.git("init", "-q", "-b", "main")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")

    def git(self, *args):
        env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull)
        return subprocess.run(
            ["git", "-C", str(self.root), *args], check=True, env=env,
            capture_output=True,
        )

    def restore(self):
        self.module.restore()
        self.assertTrue(self.target.is_file())
        self.assertFalse(self.target.is_symlink())
        self.assertEqual(self.target.read_text(), "-- original\n")

    def test_fresh_restore_and_default_source(self):
        self.restore()
        config = self.home / ".config/chezmoi/chezmoi.toml"
        self.assertIn(f'sourceDir = "{self.root}"', config.read_text())
        result = subprocess.run(
            ["chezmoi", "--config", str(config), "--destination", str(self.home),
             "verify", "--exclude=scripts"], capture_output=True,
        )
        self.assertEqual(result.returncode, 0)

    def test_restore_cli_matches_ordinary_chezmoi_and_permissions(self):
        scripts = self.root / "scripts"
        scripts.mkdir()
        shutil.copy2(ROOT / "scripts/dotfiles.py", scripts / "dotfiles.py")
        subprocess.run(
            ["python3", str(scripts / "dotfiles.py"), "restore"],
            check=True, capture_output=True,
        )
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o644)
        result = subprocess.run(
            ["chezmoi", "verify", "--exclude=scripts"], capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_restore_twice_and_preserve_unmanaged_file(self):
        untouched = self.home / "unmanaged.txt"
        untouched.write_text("leave me\n")
        self.restore()
        modified = self.target.stat().st_mtime_ns
        self.restore()
        self.assertEqual(self.target.stat().st_mtime_ns, modified)
        self.assertEqual(untouched.read_text(), "leave me\n")

    def test_existing_file_is_backed_up(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text("-- user config\n")
        self.restore()
        backups = list((self.module.STATE / "backups").glob("*/.config/rex/init.lua"))
        self.assertTrue(any(p.read_text() == "-- user config\n" for p in backups))

    def test_symlink_is_backed_up_with_contents(self):
        original = self.home / "old.lua"
        original.write_text("-- old symlink target\n")
        self.target.parent.mkdir(parents=True)
        self.target.symlink_to(original)
        self.restore()
        backups = list((self.module.STATE / "backups").glob("*/symlink-contents/.config/rex/init.lua"))
        self.assertTrue(any(p.read_text() == original.read_text() for p in backups))
        self.assertEqual(original.read_text(), "-- old symlink target\n")

    def test_live_changes_are_captured(self):
        self.restore()
        self.target.write_text("-- changed locally\n")
        self.module.backup()
        self.assertEqual(self.source.read_text(), "-- changed locally\n")

    def test_secret_is_rejected_without_disclosing_value(self):
        self.restore()
        value = "sample-sensitive-value-12345"
        self.target.write_text(f'API_TOKEN="{value}"\n')
        with self.assertRaises(RuntimeError) as error:
            self.module.backup()
        self.assertNotIn(value, str(error.exception))
        self.assertEqual(self.source.read_text(), "-- original\n")

    def test_json_secret_in_source_is_rejected(self):
        self.restore()
        self.source.write_text('{\n  "api_key": "sample-sensitive-value-12345"\n}\n')
        with self.assertRaisesRegex(RuntimeError, "Possible secret"):
            self.module.backup()

    def test_source_edits_are_not_overwritten(self):
        self.restore()
        self.source.write_text("-- pending source edit\n")
        self.target.write_text("-- pending live edit\n")
        with self.assertRaisesRegex(RuntimeError, "Repository edits need review"):
            self.module.backup()
        self.assertEqual(self.source.read_text(), "-- pending source edit\n")

    def test_live_symlink_is_not_captured(self):
        self.restore()
        other = self.home / "other.lua"
        other.write_text("-- other\n")
        self.target.unlink()
        self.target.symlink_to(other)
        with self.assertRaisesRegex(RuntimeError, "symlink/non-file"):
            self.module.backup()

    def test_templates_are_preserved(self):
        template = self.root / "home/dot_zprofile.tmpl"
        template.write_text("home={{ .chezmoi.homeDir }}\n")
        self.restore()
        (self.home / ".zprofile").write_text("local edit\n")
        with self.assertRaisesRegex(RuntimeError, "Template changes need"):
            self.module.backup()
        self.assertEqual(template.read_text(), "home={{ .chezmoi.homeDir }}\n")

    def test_unapproved_config_is_not_captured(self):
        (self.root / "home/dot_unapproved").write_text("unreviewed\n")
        self.restore()
        with self.assertRaisesRegex(RuntimeError, "not approved"):
            self.module.backup()

    def test_source_inline_git_identity_is_rejected(self):
        source = self.root / "home/private_dot_gitconfig"
        source.write_text('[user]\nname = Example Person\nemail = person@example.invalid\n')
        with self.assertRaisesRegex(RuntimeError, "Git identity must stay"):
            self.module.audit_sources()

    def test_live_inline_git_identity_is_not_captured(self):
        source = self.root / "home/private_dot_gitconfig"
        source.write_text('[include]\npath = ~/.gitconfig.local\n')
        policy = json.loads(self.module.POLICY.read_text())
        policy["files"].append(".gitconfig")
        self.module.POLICY.write_text(json.dumps(policy))
        self.git("add", "home", "config")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "Git include fixture")
        self.restore()
        (self.home / ".gitconfig").write_text('[user]\nname = Example Person\n')
        with self.assertRaisesRegex(RuntimeError, "Git identity must stay"):
            self.module.backup()
        self.assertNotIn("Example Person", source.read_text())

    def test_literal_weather_location_is_rejected(self):
        source = self.root / "home/dot_zprofile"
        source.write_text("alias weather='curl wttr.in/ExampleCity,ExampleRegion?u&F'\n")
        with self.assertRaisesRegex(RuntimeError, "Weather location must stay"):
            self.module.audit_sources()

    def test_local_preferences_cannot_enter_source(self):
        source = self.root / "home/private_dot_gitconfig.local"
        source.write_text("[user]\nname = Example Person\n")
        with self.assertRaisesRegex(RuntimeError, "Machine-local preferences"):
            self.module.audit_sources()

    def test_restore_preserves_local_identity_and_shell_preferences(self):
        source = self.root / "home/private_dot_gitconfig"
        source.write_text('[include]\npath = ~/.gitconfig.local\n')
        local_git = self.home / ".gitconfig.local"
        local_git.write_text('[user]\nname = Example Person\nemail = person@example.invalid\n')
        local_shell = self.home / ".config/new-setup/local.zsh"
        local_shell.parent.mkdir(parents=True)
        local_shell.write_text("export DOTFILES_WEATHER_LOCATION=ExampleCity\n")
        self.restore()
        identity = subprocess.run(
            ["git", "config", "--global", "--includes", "--get", "user.email"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        self.assertEqual(identity, "person@example.invalid")
        self.assertIn("ExampleCity", local_shell.read_text())
        self.assertIn("Example Person", local_git.read_text())
        self.assertNotIn("Example Person", source.read_text())

    def test_local_preferences_are_ignored_by_chezmoi(self):
        shutil.copy2(ROOT / "home/.chezmoiignore", self.root / "home/.chezmoiignore")
        (self.root / "home/private_dot_gitconfig.local").write_text("local only\n")
        local_dir = self.root / "home/dot_config/new-setup"
        local_dir.mkdir(parents=True)
        (local_dir / "local.zsh").write_text("local only\n")
        self.assertNotIn(".gitconfig.local", self.module.managed())
        self.assertNotIn(".config/new-setup/local.zsh", self.module.managed())

    def test_zsh_weather_uses_local_location_and_handles_missing_value(self):
        text = (ROOT / "home/private_dot_zshrc.tmpl").read_text()
        function = re.search(r"(?ms)^function weather \{\n.*?^\}", text).group()
        script = function + """
DOTFILES_WEATHER_LOCATION='Example City,Region'
function curl { print -r -- "$1"; }
weather
"""
        result = subprocess.run(["zsh", "-fc", script], check=True, capture_output=True, text=True)
        self.assertEqual(result.stdout.strip(), "https://wttr.in/Example%20City,Region?u&F")
        result = subprocess.run(
            ["zsh", "-fc", function + "\nunset DOTFILES_WEATHER_LOCATION\nweather"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("local.zsh", result.stderr)

    @unittest.skipUnless(shutil.which("fish"), "fish is required")
    def test_fish_weather_uses_local_location_and_handles_missing_value(self):
        text = (ROOT / "home/dot_config/private_fish/private_config.fish.tmpl").read_text()
        function = re.search(r"(?ms)^function weather\n.*?^end$", text).group()
        script = function + """
set -gx DOTFILES_WEATHER_LOCATION 'Example City,Region'
function curl
    printf '%s\\n' "$argv[1]"
end
weather
"""
        result = subprocess.run(
            ["fish", "--no-config", "-c", script], check=True, capture_output=True, text=True,
        )
        self.assertEqual(result.stdout.strip(), "https://wttr.in/Example%20City%2CRegion?u&F")
        result = subprocess.run(
            ["fish", "--no-config", "-c",
             function + "\nset -e DOTFILES_WEATHER_LOCATION\nweather"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("local.fish", result.stderr)

    def test_full_repository_restores_to_an_empty_home(self):
        shutil.copytree(ROOT / "home", self.root / "home", dirs_exist_ok=True)
        shutil.copy2(ROOT / "config/dotfiles.json", self.root / "config/dotfiles.json")
        self.module.restore()
        self.module.chezmoi("verify", "--exclude=scripts")
        self.assertFalse(self.target.is_symlink())
        self.assertIn("ctrl+alt+s", self.target.read_text())
        self.assertIn(str(self.home), (self.home / ".zprofile").read_text())
        self.assertIn(f'{self.home}/.local/bin', (self.home / ".zprofile").read_text())

    def test_restore_does_not_run_chezmoi_scripts(self):
        sentinel = self.home / "hook-ran"
        hook = self.root / "home/run_after_unexpected.sh"
        hook.write_text(f'#!/bin/sh\ntouch "{sentinel}"\n')
        self.restore()
        self.assertFalse(sentinel.exists())

    def prepare_backup_script(self):
        scripts = self.root / "scripts"
        scripts.mkdir()
        for name in ("backup.zsh", "backup-configs.zsh", "dotfiles.py"):
            shutil.copy2(ROOT / "scripts" / name, scripts / name)
        commands = self.home / "fake-bin"
        commands.mkdir()
        for name in ("brew", "spicetify", "osascript"):
            stub = commands / name
            stub.write_text("#!/bin/sh\nexit 0\n")
            stub.chmod(0o755)
        self.git("add", "scripts")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "backup fixture")
        # Local identity avoids dependence on the user's Git configuration.
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        return dict(
            os.environ, HOME=str(self.home),
            PATH=str(commands) + os.pathsep + os.environ["PATH"],
            AUTO_PUSH="false", LEGACY_MACKUP="false", GIT_CONFIG_GLOBAL=os.devnull,
        )

    def test_backup_script_captures_and_commits_without_applying(self):
        self.restore()
        env = self.prepare_backup_script()
        self.target.write_text("-- live backup test\n")
        before = self.git("rev-parse", "HEAD").stdout
        subprocess.run(
            ["zsh", str(self.root / "scripts/backup.zsh")],
            check=True, env=env, capture_output=True,
        )
        self.assertEqual(self.source.read_text(), "-- live backup test\n")
        self.assertEqual(self.target.read_text(), "-- live backup test\n")
        self.assertNotEqual(self.git("rev-parse", "HEAD").stdout, before)
        self.assertTrue((self.module.STATE / "last_wallpaper_state.txt").is_file())
        self.assertFalse((self.root / "last_wallpaper_state.txt").exists())
        self.assertNotIn(
            b"last_wallpaper_state.txt", self.git("ls-files").stdout,
        )

    def test_backup_script_does_not_commit_existing_staged_work(self):
        self.restore()
        env = self.prepare_backup_script()
        unrelated = self.root / "unrelated.txt"
        unrelated.write_text("user work\n")
        self.git("add", "unrelated.txt")
        before = self.git("rev-parse", "HEAD").stdout
        result = subprocess.run(
            ["zsh", str(self.root / "scripts/backup.zsh")],
            env=env, capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout, before)
        self.assertIn(b"unrelated.txt", self.git("diff", "--cached", "--name-only").stdout)


if __name__ == "__main__":
    unittest.main()
