"""Scan a folder for leaked secrets before publishing it publicly.

Detects private keys, Google Drive folder IDs, GitHub/OpenAI style tokens,
email addresses and personal Windows user paths. Exit code 1 when anything is
found so it can gate a ``git push``.

CLI:
    python scan_secrets.py [PATH]
    python scan_secrets.py --selftest
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv"}
TEXT_EXTS = {
    ".md", ".txt", ".py", ".yaml", ".yml", ".json", ".toml", ".ini",
    ".cfg", ".sh", ".ps1", ".bat", ".js", ".ts", ".html", ".css", "",
}
PATTERNS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private_key"),
    (re.compile(r"\b1[A-Za-z0-9_-]{32}\b"), "google_drive_folder_id"),
    (re.compile(r"\b(?:ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{20,}\b"), "github_token"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "api_key"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "email"),
    (re.compile(r"\b[A-Za-z]:\\\\?Users\\\\?[^\\\s\"']+"), "windows_user_path"),
]


def scan_text(text: str):
    hits = []
    for pattern, label in PATTERNS:
        for match in pattern.finditer(text):
            hits.append((label, match.group(0)))
    return hits


def scan_dir(root: Path):
    findings = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() not in TEXT_EXTS:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, value in scan_text(line):
                findings.append((path, lineno, label, value))
    return findings


def selftest() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        leak_address = "secret" + "@" + "example" + ".org"
        (root / "leak.md").write_text(f"contact: {leak_address}\n", encoding="utf-8")
        (root / "clean.md").write_text("no secrets here, just Thai text\n", encoding="utf-8")
        found = scan_dir(root)
        assert any(f[2] == "email" for f in found), found
        assert all(f[0].name == "leak.md" for f in found), found
    print("SCAN SELFTEST OK")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", default=".")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()

    if args.selftest:
        selftest()
        return 0

    root = Path(args.path).resolve()
    findings = scan_dir(root)
    if not findings:
        print(f"OK: no secrets found in {root}")
        return 0
    for path, lineno, label, value in findings:
        print(f"{path}:{lineno}: {label}: {value}")
    print(f"FAIL: {len(findings)} potential secret(s) found")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
