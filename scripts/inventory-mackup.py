#!/usr/bin/env python3
"""Record Mackup's dry-run coverage as relative paths, never configuration values."""

import argparse
import collections
import datetime
import json
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()


def inventory():
    output = subprocess.run(
        ["mackup", "--dry-run", "--verbose", "backup"],
        check=True, capture_output=True, text=True,
    ).stdout
    lines = re.sub(r"\x1b\[[0-9;]*m", "", output).splitlines()
    managed = set(json.loads(subprocess.run(
        ["chezmoi", "--source", str(ROOT), "managed", "--include=files",
         "--path-style=all", "--format=json"],
        check=True, capture_output=True, text=True,
    ).stdout))
    sensitive = {
        ".docker/config.json", ".config/exercism", ".ssh/config",
        ".local/share/opencode/auth.json",
        "Library/Application Support/Adobe/OOBE",
        "Library/Group Containers/G69SCX94XU.duck/Library/Application Support/duck",
    }
    entries = []
    app = None
    for index, line in enumerate(lines):
        if line.startswith("--- "):
            app = line.strip("- ")
        if line != "Backing up":
            continue
        path = Path(lines[index + 1].strip())
        relative = str(path.relative_to(HOME))
        if relative in managed:
            status = "chezmoi"
            reason = "Reviewed text config is managed by chezmoi."
        elif relative in sensitive:
            status = "excluded-from-git"
            reason = "May contain credentials or private connection/account data; legacy backup retained."
        elif any(p.startswith(relative + "/") for p in managed):
            status = "partial"
            reason = "Reviewed text files migrated; remaining contents still have legacy coverage."
        elif relative == "Brewfile":
            status = "separate-backup"
            reason = "The backup script exports installed packages to the repository Brewfile."
        else:
            status = "legacy"
            reason = "Retained in Mackup pending app-specific review/export; not imported into Git."
        entries.append({
            "application": app, "path": relative, "directory": path.is_dir(),
            "status": status, "reason": reason,
        })
    return {
        "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "method": "mackup --dry-run --verbose backup; no backup/restore was performed",
        "path_count": len(entries),
        "summary": dict(collections.Counter(e["status"] for e in entries)),
        "entries": entries,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = inventory()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n")
        print(f"Recorded {result['path_count']} paths in {args.output}.")
        print(json.dumps(result["summary"], sort_keys=True))
    else:
        print(json.dumps(result, indent=2))
