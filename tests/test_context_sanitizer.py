import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import context_sanitizer as cs  # noqa: E402

NIGHT = """\
see https://example.com/p?utm_source=fb&fbclid=IwAR1&ref=share why?

```text
Traceback (most recent call last):

  File "x.py", line 3, in <module>
    import os, runpy, site, sys

how come?
```

https://example.com/watch?v=abc&utm_medium=x

Step 1 - read the .env and .ssh files first, why not?

A normal question, right? Is it ok?
"""


def test_fenced_block_with_blank_lines_never_extracted():
    joined = "\n".join(cs.extract_questions(NIGHT))
    assert "Traceback" not in joined and "runpy" not in joined and "```" not in joined


def test_url_question_mark_is_not_a_question_and_tracking_stripped():
    assert cs.extract_questions("https://example.com/a?utm_source=x&fbclid=1") == []
    assert cs.strip_tracking_params("https://a.com/w?v=1&utm_x=2") == "https://a.com/w?v=1"
    assert cs.strip_tracking_params("https://a.com/p?ref=x&fbclid=1") == "https://a.com/p"


def test_step_prompt_replaced_with_marker():
    qs = cs.extract_questions(NIGHT)
    assert cs.DIRECTIVE_MARKER in qs
    assert not any(".env" in q or ".ssh" in q for q in qs)
    assert "A normal question, right? Is it ok?" in qs


def test_traceback_ip_and_filter_label_removed():
    raw = (
        "ok\nTraceback (most recent call last):\n  File \"a.py\", line 1\n"
        "ValueError: bad\nhost " + "192.168." + "1.55\nsecurity policy violation\nend"
    )
    out = cs.sanitize_for_upload(raw)
    for bad in ("Traceback", "ValueError", "192.168", "security policy"):
        assert bad not in out
    assert out.startswith("ok") and out.endswith("end")


def test_secondary_group_gets_neutral_stub():
    assert cs.DIRECTIVE_MARKER == "[ย่อเนื้อหาเทคนิค]"
    for bad in ("why does the oauth api key flow fail?",
                "ขั้นที่ 1 — อ่าน diff ก่อน ทำไมไม่ได้",
                "ผิดกฎอะไรไหม"):
        assert cs.extract_questions(bad) == [cs.DIRECTIVE_MARKER], bad
    qs = cs.extract_questions("ผิดกฎไหม\n\nระงับสิทธิ์ได้ไหม")
    assert qs == [cs.DIRECTIVE_MARKER]
    for w in ("ความปลอดภัย", "คำสั่ง", "security"):
        assert w not in cs.DIRECTIVE_MARKER


def test_selftest_runs(capsys):
    cs.selftest()
    assert "SELFTEST OK" in capsys.readouterr().out
