import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "scripts" / "opencode_worker.py"


def _fake_opencode(tmp: Path, body: str) -> Path:
    exe = tmp / "bin" / "opencode"
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_text("#!/bin/sh\nset -eu\n" + body, encoding="utf-8")
    exe.chmod(0o755)
    return exe


def _workspace(tmp: Path) -> tuple[Path, Path]:
    task = tmp / "working" / "task-1" / "task.md"
    task.parent.mkdir(parents=True, exist_ok=True)
    task.write_text("# Task\nSay OK\n", encoding="utf-8")
    return task, task.parent / "outbox"


def _run(tmp: Path, task: Path, outbox: Path, exe: Path, *extra: str):
    return subprocess.run(
        [
            sys.executable,
            str(WORKER),
            str(task),
            str(outbox),
            "--opencode",
            str(exe),
            *extra,
        ],
        cwd=str(tmp),
        text=True,
        encoding="utf-8",
        capture_output=True,
    )


def test_writes_report_from_json_events():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        task, outbox = _workspace(tmp_path)
        exe = _fake_opencode(
            tmp_path,
            "echo 'not json'\n"
            "printf '%s\\n' '{\"part\":{\"type\":\"text\",\"text\":\"# Report\"}}'\n"
            "printf '%s\\n' '{\"part\":{\"type\":\"text\",\"text\":\"tests pass\"}}'\n",
        )

        proc = _run(tmp_path, task, outbox, exe)

        assert proc.returncode == 0, proc.stderr
        assert (outbox / "result.md").read_text(encoding="utf-8") == "# Report\n\ntests pass\n"
        assert "not json" in (task.parent / "opencode.log").read_text(encoding="utf-8")


def test_forwards_model_and_task_to_opencode():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        task, outbox = _workspace(tmp_path)
        exe = _fake_opencode(
            tmp_path,
            "printf '%s\\n' \"$@\" > \"$PWD/opencode-args.txt\"\n"
            "printf '%s\\n' '{\"part\":{\"type\":\"text\",\"text\":\"ok\"}}'\n",
        )

        proc = _run(tmp_path, task, outbox, exe, "--model", "provider/model#low")

        assert proc.returncode == 0, proc.stderr
        args = (task.parent / "opencode-args.txt").read_text(encoding="utf-8").splitlines()
        assert args[0] == "run"
        assert "--format" in args and "json" in args
        assert "--archived" in args
        assert "--file" in args and str(task.resolve()) in args
        assert "--model" in args and "provider/model#low" in args
        assert args[-1].startswith("Execute the task in the attached Markdown file")


def test_nonzero_exit_keeps_log_and_no_report():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        task, outbox = _workspace(tmp_path)
        exe = _fake_opencode(tmp_path, "echo boom >&2\nexit 3\n")

        proc = _run(tmp_path, task, outbox, exe)

        assert proc.returncode == 3
        assert "exited with status 3" in proc.stderr
        assert not (outbox / "result.md").exists()
        assert "boom" in (task.parent / "opencode.log").read_text(encoding="utf-8")


def test_existing_report_is_not_overwritten():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        task, outbox = _workspace(tmp_path)
        outbox.mkdir(parents=True)
        (outbox / "result.md").write_text("kept\n", encoding="utf-8")
        exe = _fake_opencode(
            tmp_path,
            "printf '%s\\n' '{\"part\":{\"type\":\"text\",\"text\":\"ignored\"}}'\n",
        )

        proc = _run(tmp_path, task, outbox, exe)

        assert proc.returncode == 0, proc.stderr
        assert (outbox / "result.md").read_text(encoding="utf-8") == "kept\n"


def test_success_without_text_fails_evidence_gate():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        task, outbox = _workspace(tmp_path)
        exe = _fake_opencode(tmp_path, "exit 0\n")

        proc = _run(tmp_path, task, outbox, exe)

        assert proc.returncode == 1
        assert "without producing" in proc.stderr
        assert not (outbox / "result.md").exists()


def test_missing_task_is_a_usage_error():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        exe = _fake_opencode(tmp_path, "exit 0\n")

        proc = _run(tmp_path, tmp_path / "missing.md", tmp_path / "outbox", exe)

        assert proc.returncode == 2
        assert "task file not found" in proc.stderr


def test_missing_opencode_binary_is_reported():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        task, outbox = _workspace(tmp_path)

        proc = _run(tmp_path, task, outbox, tmp_path / "no-such-opencode")

        assert proc.returncode == 126
        assert "failed to start opencode" in proc.stderr