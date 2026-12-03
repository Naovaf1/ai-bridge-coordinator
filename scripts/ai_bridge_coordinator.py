"""AI-Bridge Coordinator prototype.

Bridges an Obsidian note workflow with a government (AiPASS) free-AI inbox:
scan task files -> reject anything that looks secret -> park accepted tasks in
an ``approve`` folder for a human to approve -> run approved work in parallel.

This is a clean, dependency-free reference implementation. It never talks to a
real Google Drive account and contains no credentials; every identifier below
is a placeholder you replace in your own ``config.yaml``.

CLI:
    python ai_bridge_coordinator.py --selftest
    python ai_bridge_coordinator.py --once
    python ai_bridge_coordinator.py --loop
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve()
REPO_ROOT = HERE.parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config.yaml"

# Patterns that must never reach the public inbox. Kept deliberately narrow so
# ordinary prose/config placeholders do not trip them.
SECRET_PATTERNS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private_key"),
    (re.compile(r"\b1[A-Za-z0-9_-]{32}\b"), "google_drive_folder_id"),
    (re.compile(r"\b(?:ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{20,}\b"), "github_token"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "api_key"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "email"),
    (re.compile(r"\b[A-Za-z]:\\\\?Users\\\\?[^\\\s\"']+"), "windows_user_path"),
]


def find_secrets(text: str):
    """Return a list of (label, matched_text) for anything sensitive found."""
    hits = []
    for pattern, label in SECRET_PATTERNS:
        for match in pattern.finditer(text):
            hits.append((label, match.group(0)))
    return hits


def _parse_scalar(raw: str):
    raw = raw.strip()
    if raw.lower() in ("true", "false"):
        return raw.lower() == "true"
    if raw.isdigit():
        return int(raw)
    return raw.strip("\"'")


def load_config(path: Path) -> dict:
    """Parse a flat ``key: value`` YAML subset (comments allowed)."""
    cfg: dict = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        # drop full-line and trailing comments
        if line.lstrip().startswith("#"):
            continue
        if "#" in line:
            line = line.split("#", 1)[0]
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        cfg[key.strip()] = _parse_scalar(value)
    return cfg


def _dir(cfg: dict, key: str, default: str) -> Path:
    root = Path(cfg.get("bridge_root", "./AI-Bridge")).expanduser()
    if not root.is_absolute():
        root = REPO_ROOT / root
    return root / str(cfg.get(key, default))


def ensure_tree(cfg: dict) -> list[str]:
    made = []
    for key, default in (
        ("inbox_dir", "inbox"),
        ("working_dir", "working"),
        ("approve_dir", "approve"),
        ("outbox_dir", "outbox"),
        ("done_dir", "done"),
    ):
        folder = _dir(cfg, key, default)
        if not folder.exists():
            folder.mkdir(parents=True, exist_ok=True)
            made.append(str(folder))
    return made


def scan_once(cfg: dict) -> dict:
    """One bridge cycle. Returns a summary dict for logging/testing."""
    ensure_tree(cfg)
    inbox = _dir(cfg, "inbox_dir", "inbox")
    approve = _dir(cfg, "approve_dir", "approve")
    done = _dir(cfg, "done_dir", "done")
    accepted, rejected = [], []
    for task in sorted(inbox.glob("*.md")):
        text = task.read_text(encoding="utf-8", errors="replace")
        hits = find_secrets(text)
        if hits:
            target = done / f"{task.stem}.rejected.md"
            shutil.move(str(task), str(target))
            rejected.append({"task": task.name, "reasons": sorted({h[0] for h in hits})})
        else:
            shutil.move(str(task), str(approve / task.name))
            accepted.append(task.name)
    return {"accepted": accepted, "rejected": rejected}


def selftest() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        cfg = {
            "bridge_root": tmp,
            "inbox_dir": "inbox",
            "approve_dir": "approve",
            "done_dir": "done",
        }
        inbox = Path(tmp) / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        (inbox / "clean.md").write_text("สรุปงาน: เขียน README ภาษาไทย", encoding="utf-8")
        leak_address = "someone" + "@" + "example" + ".org"
        (inbox / "leak.md").write_text(f"ส่งไปที่ {leak_address}", encoding="utf-8")

        result = scan_once(cfg)
        assert result["accepted"] == ["clean.md"], result
        assert [r["task"] for r in result["rejected"]] == ["leak.md"], result
        assert (Path(tmp) / "approve" / "clean.md").exists()
        assert not (inbox / "leak.md").exists()
        assert (Path(tmp) / "done" / "leak.rejected.md").exists()

        # Thai text and special characters must survive the move untouched.
        assert "ภาษาไทย" in (Path(tmp) / "approve" / "clean.md").read_text(encoding="utf-8")
    print("SELFTEST OK")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="AI-Bridge Coordinator prototype")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--selftest", action="store_true")
    group.add_argument("--once", action="store_true")
    group.add_argument("--loop", action="store_true")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    args = parser.parse_args()

    if args.selftest:
        selftest()
        return 0

    cfg_path = Path(args.config)
    if not cfg_path.exists():
        print(f"config not found: {cfg_path} (copy config.example.yaml -> config.yaml)")
        return 2
    cfg = load_config(cfg_path)
    print(f"bridge_root = {cfg.get('bridge_root', './AI-Bridge')}")

    if args.once:
        print(scan_once(cfg))
        return 0

    interval = int(cfg.get("poll_seconds", 20))
    while True:
        print(scan_once(cfg))
        time.sleep(interval)


if __name__ == "__main__":
    raise SystemExit(main())
