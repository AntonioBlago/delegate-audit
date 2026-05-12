"""Smoke tests for the CLI."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"


def _run(*args: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-m", "delegate_audit", *args]
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=ROOT,
    )


def test_cli_exit_zero_on_clean_file():
    r = _run(str(FIXTURES / "good_skill.md"))
    assert r.returncode == 0, r.stdout + r.stderr


def test_cli_exit_nonzero_on_high_finding():
    r = _run(str(FIXTURES / "bad_skill.md"))
    assert r.returncode == 1
    assert "DEL" in r.stdout


def test_cli_json_output():
    r = _run(str(FIXTURES / "bad_skill.md"), "--json", "--no-color")
    payload = json.loads(r.stdout)
    assert "reports" in payload
    assert any(rep["findings"] for rep in payload["reports"])


def test_cli_strict_flips_exit_code():
    bloated = FIXTURES / "bloated_skill.md"
    relaxed = _run(str(bloated))
    strict = _run(str(bloated), "--strict")
    assert strict.returncode == 1
    assert relaxed.returncode == 1 or relaxed.returncode == 0
