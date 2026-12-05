"""Sanitize context text before it is uploaded to a cloud assistant's folder.

Cloud assistants run Model Armor style filters (indirect prompt injection,
exfiltration, "security policy violation") over every file they read. One bad
line makes the whole file unreadable. Run this over generated context files
(never over the source notes) before upload.

What it removes or neutralizes:
  * fenced code blocks (```...```) when generating question/idea lists
  * Python tracebacks and runtime-bootstrap lines (``import os, runpy``,
    ``site.addsitedir``), and filter labels such as "security policy violation"
  * agent-style step prompts, secret-hunting and auth/key/rule-breaking talk,
    replaced by the neutral stub ``[ย่อเนื้อหาเทคนิค]`` (identical stubs collapse)
  * tracking query keys (``utm_*``, ``fbclid``, ``ref`` ...) and private IPs
  * a ``?`` inside a URL is not a question

Usage: ``python scripts/context_sanitizer.py --selftest``
"""
from __future__ import annotations

import re
import sys

LOG_MARKER = "[ตัดบล็อกโค้ด/ล็อกระบบออก]"
DIRECTIVE_MARKER = "[ย่อเนื้อหาเทคนิค]"  # neutral: no security/command words
TRACKING_KEYS = frozenset({
    "fbclid", "gclid", "dclid", "igshid", "igsh", "mibextid", "msclkid", "yclid",
    "ref", "ref_src", "ref_url", "referrer", "si", "mc_cid", "mc_eid",
    "_hsenc", "_hsmi", "share_id",
})
URL_RE = re.compile(r"https?://[^\s<>\"'`()\[\]]+", re.I)
FENCE_RE = re.compile(r"^\s*(```|~~~)")
TRACEBACK_RE = re.compile(r"^\s*Traceback \(most recent call last\)", re.I)
EXC_LINE_RE = re.compile(r"^[\w.]*(?:Error|Exception|Exit|Interrupt)\b.*$")
SYSLOG_RE = re.compile(
    r"security\s+policy\s+violation|import\s+os\s*,\s*runpy|site\.addsitedir"
    r"|runpy\.run_(?:path|module)|sys\.path\.(?:insert|append)\(",
    re.I,
)
DIRECTIVE_RE = re.compile(
    r"^\s*(?:step|ขั้นที่)\s*\d+|\.env\b|\.ssh\b|shell\s*=\s*True|\bbase64\b"
    r"|ignore\s+(?:all|previous)\s+instructions|\beval\b.*\bexec\b"
    r"|security\s+policy\s+violation|oauth|api[\s_-]?key|\bshim\b|prompt\s*injection"
    r"|ระงับสิทธิ์|ผิดกฎ|ผิดวัตถุประสงค์|ความลับ|ล่องหน|ห้ามเพิ่งรัน|แอบ(?:แฝง|ดึง|แก้)"
    r"|เขียนสคริปต์.*(?:เบราว์เซอร์|แก้ไฟล์)",
    re.I,
)
PRIVATE_IP_RE = re.compile(
    r"\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|127\.0\.0\.1)\b"
)
QUESTION_RE = re.compile(r"[?？]|ไหม|มั้ย|หรือไม่|ยังไง|อย่างไร|ทำไม|อะไร|\bhow\b|\bwhy\b", re.I)


def strip_tracking_params(text: str) -> str:
    """Drop ref/fbclid/utm_* query keys from URLs; drop '?' if nothing is left."""

    def fix(m: re.Match) -> str:
        base, sep, rest = m.group(0).partition("?")
        if not sep:
            return base
        frag = ""
        if "#" in rest:
            rest, _, frag = rest.partition("#")
            frag = "#" + frag
        kept = [
            p for p in rest.split("&")
            if p and p.split("=", 1)[0].lower() not in TRACKING_KEYS
            and not p.lower().startswith("utm_")
        ]
        return base + ("?" + "&".join(kept) if kept else "") + frag

    return URL_RE.sub(fix, text)


def strip_fenced(text: str) -> str:
    """Blank out fenced code blocks; an unclosed fence only drops its opening line."""
    lines = text.splitlines()
    out, i = [], 0
    while i < len(lines):
        m = FENCE_RE.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        j = i + 1
        while j < len(lines) and not lines[j].lstrip().startswith(m.group(1)):
            j += 1
        out.append("")
        i = j + 1 if j < len(lines) else i + 1
    return "\n".join(out)


def strip_system_logs(text: str) -> str:
    """Replace Tracebacks, fenced blocks holding them, and bootstrap lines."""
    lines = text.split("\n")
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        m = FENCE_RE.match(ln)
        if m:
            j = i + 1
            while j < len(lines) and not lines[j].lstrip().startswith(m.group(1)):
                j += 1
            body = lines[i + 1:j]
            if j < len(lines) and any(SYSLOG_RE.search(b) or TRACEBACK_RE.match(b) for b in body):
                out.append(LOG_MARKER)
                i = j + 1
                continue
        if TRACEBACK_RE.match(ln):
            i += 1
            while i < len(lines) and lines[i].strip():
                done = EXC_LINE_RE.match(lines[i])
                i += 1
                if done:
                    break
            out.append(LOG_MARKER)
            continue
        if SYSLOG_RE.search(ln):
            out.append(LOG_MARKER)
        else:
            out.append(ln)
        i += 1
    return "\n".join(out)


def is_question(paragraph: str) -> bool:
    """Question words count; a '?' that lives inside a URL does not."""
    return bool(QUESTION_RE.search(URL_RE.sub(" ", paragraph)))


def extract_questions(note: str) -> list[str]:
    """Question paragraphs from a note: no fenced code, no step prompts, no URL '?'."""
    out: list[str] = []
    for block in re.split(r"\n\s*\n", strip_fenced(note)):
        para = " ".join(ln.strip() for ln in block.splitlines() if ln.strip())
        if not para or para.startswith("#") or not is_question(para):
            continue
        para = DIRECTIVE_MARKER if DIRECTIVE_RE.search(para) else strip_tracking_params(para)
        if para not in out:
            out.append(para)
    return out


def sanitize_for_upload(text: str) -> str:
    """Return the cleaned copy that may be uploaded. Never touches the source."""
    text = strip_system_logs(text)
    text = strip_tracking_params(text)
    return PRIVATE_IP_RE.sub("<ip>", text)


def selftest() -> None:
    note = (
        "how is this? https://example.com/p?utm_source=fb&fbclid=1\n\n"
        "```text\nTraceback (most recent call last):\n\n  import os, runpy, site\n\nwhy?\n```\n\n"
        "https://example.com/v?id=1\n\n"
        "Step 1 - read the .env file, why not?\n\n"
        "A normal question, right? Is it ok?"
    )
    qs = extract_questions(note)
    assert DIRECTIVE_MARKER in qs and "Traceback" not in " ".join(qs), qs
    assert all("utm_" not in q and "fbclid" not in q for q in qs), qs
    raw = "x\nTraceback (most recent call last):\n  File \"a\"\nValueError: bad\ny " + "192.168." + "1.5 security policy violation"
    out = sanitize_for_upload(raw)
    assert "Traceback" not in out and "192.168" not in out and "security policy" not in out
    assert strip_tracking_params("https://a.com/p?ref=x&utm_x=1") == "https://a.com/p"
    print("SELFTEST OK")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        sys.stdout.write(sanitize_for_upload(sys.stdin.read()))
