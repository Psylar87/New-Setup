#!/usr/bin/env python3
"""Safety wrappers around chezmoi; never commit, push, or run setup hooks."""

import argparse
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid


ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()
POLICY = ROOT / "config/dotfiles.json"
STATE = HOME / ".local/state/new-setup"


def run(args, **kwargs):
    # Keep chezmoi's permission calculations consistent with ordinary CLI use.
    # Our private backup umask must not turn every normal config into mode 0600.
    kwargs.setdefault("umask", 0o022)
    return subprocess.run(args, check=True, **kwargs)


def chezmoi(*args, **kwargs):
    return run([
        "chezmoi", "--source", str(ROOT), "--destination", str(HOME),
        "--config", str(HOME / ".config/chezmoi/chezmoi.toml"),
        "--no-tty", "--mode", "file", *map(str, args),
    ], **kwargs)


def managed():
    return json.loads(chezmoi(
        "managed", "--include=files", "--path-style=all", "--format=json",
        capture_output=True, text=True,
    ).stdout)


def allowed(relative):
    policy = json.loads(POLICY.read_text())
    return relative in policy["files"] or any(
        relative.startswith(directory + "/") for directory in policy["directories"]
    )


def check_secrets(path):
    # Defense in depth, in addition to chezmoi add --secrets=error.
    # Deliberately report filenames and line numbers, never matching values.
    text = path.read_text()
    patterns = [
        r"-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----",
        r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
        r"|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{15,})",
        r"""(?im)^\s*(?:export\s+)?["']?[\w.\-]*(?:api[_-]?key|token|password|secret)"""
        r"""[\w.\-]*["']?\s*[=:]\s*["']?(?!\s*$|\$|\{|\[|false\b|true\b|none\b|null\b)"""
        r"""[A-Za-z0-9_./+\-=]{8,}""",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            line = text[:match.start()].count("\n") + 1
            raise RuntimeError(f"Possible secret in {path}:{line}; capture stopped.")


def check_privacy(path):
    name = path.name
    if name == ".gitconfig" or re.fullmatch(
        r"(?:(?:private|readonly|executable)_)*dot_gitconfig(?:\.tmpl)?", name
    ):
        result = subprocess.run(
            ["git", "config", "--no-includes", "--file", str(path),
             "--get-regexp", r"^user\.(name|email)$"],
            capture_output=True,
        )
        if result.returncode == 0:
            raise RuntimeError(f"Git identity must stay in ~/.gitconfig.local, not {path}.")
        if result.returncode != 1:
            raise RuntimeError(f"Could not audit Git configuration: {path}")
    if re.search(r"wttr\.in/[A-Za-z0-9][A-Za-z0-9,._%+-]*", path.read_text()):
        raise RuntimeError(f"Weather location must stay in machine-local settings, not {path}.")


def audit_sources():
    for source in (ROOT / "home").rglob("*"):
        if source.is_symlink():
            raise RuntimeError(f"Unexpected source symlink requires review: {source}")
        if re.fullmatch(
            r"(?:(?:private|readonly|executable)_)*dot_gitconfig\.local(?:\.tmpl)?",
            source.name,
        ) or any(part in ("new-setup", "private_new-setup")
                 for part in source.relative_to(ROOT / "home").parts):
            raise RuntimeError(f"Machine-local preferences must not be stored in home/: {source}")
        if source.is_file() and not source.name.startswith("encrypted_"):
            check_secrets(source)
            check_privacy(source)


def snapshot(paths):
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = STATE / "backups" / (stamp + "-" + uuid.uuid4().hex[:8])
    backup.mkdir(parents=True, mode=0o700)
    links = {}
    directories = {}
    for relative in paths:
        target = HOME / relative
        if not (target.exists() or target.is_symlink()):
            continue
        destination = backup / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        for parent in target.parents:
            if parent == HOME:
                break
            if parent.is_dir():
                directories[str(parent.relative_to(HOME))] = oct(parent.stat().st_mode & 0o777)
        shutil.copy2(target, destination, follow_symlinks=False)
        if target.is_symlink():
            links[relative] = os.readlink(target)
            # Preserve contents too, even if the old repository target moves.
            if target.is_file():
                contents = backup / "symlink-contents" / relative
                contents.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, contents)
    (backup / "symlinks.json").write_text(json.dumps(links, indent=2) + "\n")
    (backup / "directories.json").write_text(json.dumps(directories, indent=2) + "\n")
    print(f"Pre-restore backup: {backup}")
    return backup


def restore():
    paths = managed()
    snapshot([*paths, ".config/chezmoi/chezmoi.toml"])
    # Initialize normal chezmoi commands to use this checkout.
    chezmoi("init")
    # No implicit run_ scripts: machine setup remains in scripts/setup.zsh.
    chezmoi("apply", "--exclude=scripts", "--force")
    chezmoi("verify", "--exclude=scripts")
    print("Restored and verified chezmoi-managed configs. Reload affected apps.")


def backup():
    changes = []
    templates = []
    # Audit the source too: staging home/ must not publish a newly introduced secret.
    audit_sources()
    for relative, entry in managed().items():
        if not allowed(relative):
            raise RuntimeError(f"Config is not approved for unattended backup: {relative}")
        source = Path(entry["sourceAbsolute"])
        target = HOME / relative
        if not target.exists():
            print(f"Missing live config left in repository: {relative}", file=sys.stderr)
            continue
        if target.is_symlink() or not target.is_file():
            raise RuntimeError(f"Refusing to capture a symlink/non-file: {target}")
        if source.name.endswith(".tmpl") or source.name.startswith("encrypted_"):
            try:
                chezmoi("verify", target, capture_output=True)
            except subprocess.CalledProcessError:
                templates.append(relative)
            continue
        if target.read_bytes() == source.read_bytes():
            continue
        check_secrets(target)
        check_privacy(target)
        # Do not overwrite unapplied edits to tracked repository files.
        dirty = subprocess.run(
            ["git", "-C", str(ROOT), "diff", "--quiet", "HEAD", "--", str(source)],
            capture_output=True,
        )
        if dirty.returncode:
            raise RuntimeError(f"Repository edits need review before capture: {relative}")
        changes.append(target)
    if templates:
        raise RuntimeError(
            "Template changes need chezmoi edit/merge before backup: " + ", ".join(templates)
        )
    # Preflight all files before touching the source state.
    for target in changes:
        try:
            chezmoi("add", "--secrets=error", "--recursive=false", "--", target,
                    capture_output=True)
        except subprocess.CalledProcessError:
            raise RuntimeError(f"chezmoi refused to capture {target}; no Git commit was made.")
    print(f"Captured {len(changes)} changed approved config(s); templates were preserved.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("restore", "backup", "check", "audit"))
    args = parser.parse_args()
    os.umask(0o077)
    if not shutil.which("chezmoi"):
        raise RuntimeError("chezmoi is missing; run brew install chezmoi first.")
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    if args.command == "restore":
        restore()
    elif args.command == "backup":
        backup()
    elif args.command == "check":
        chezmoi("verify", "--exclude=scripts")
        print("All managed configs match.")
    else:
        audit_sources()
        print("Source secret/privacy safeguards passed.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print(f"Dotfiles: {error}", file=sys.stderr)
        sys.exit(1)
