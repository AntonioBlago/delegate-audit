"""Unit tests for the four DELEGATE-52 rules."""
from pathlib import Path

import pytest

from delegate_audit.rules import (
    rule_context_rot,
    rule_diff_checks_present,
    rule_pipeline_length,
    rule_retrieval_not_round_trip,
    run_rules,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.fixture
def good() -> str:
    return _load("good_skill.md")


@pytest.fixture
def bad() -> str:
    return _load("bad_skill.md")


@pytest.fixture
def bloated() -> str:
    return _load("bloated_skill.md")


# ---- Rule 1 ----------------------------------------------------------------

def test_pipeline_length_passes_when_short(good):
    assert rule_pipeline_length(good) == []


def test_pipeline_length_flags_long_pipeline_without_diff(bad):
    findings = rule_pipeline_length(bad)
    assert len(findings) == 1
    assert findings[0].rule_id == "DEL01"
    assert findings[0].severity == "high"


# ---- Rule 2 ----------------------------------------------------------------

def test_retrieval_passes_with_source_tags(good):
    assert rule_retrieval_not_round_trip(good) == []


def test_retrieval_flags_when_no_source_anchor(bad):
    findings = rule_retrieval_not_round_trip(bad)
    assert len(findings) == 1
    assert findings[0].rule_id == "DEL02"
    assert findings[0].severity == "high"


def test_retrieval_skips_single_phase(bloated):
    assert rule_retrieval_not_round_trip(bloated) == []


# ---- Rule 3 ----------------------------------------------------------------

def test_diff_check_passes_when_present(good):
    assert rule_diff_checks_present(good) == []


def test_diff_check_flags_when_missing(bad):
    findings = rule_diff_checks_present(bad)
    assert len(findings) == 1
    assert findings[0].rule_id == "DEL03"
    assert findings[0].severity == "high"


def test_diff_check_skips_short_pipeline(good):
    short = "## Phase 1 - x\n## Phase 2 - y\n"
    assert rule_diff_checks_present(short) == []


# ---- Rule 4 ----------------------------------------------------------------

def test_context_rot_passes_for_short_file(good):
    assert rule_context_rot(good) == []


def test_context_rot_flags_bloated(bloated):
    findings = rule_context_rot(bloated)
    assert len(findings) == 1
    assert findings[0].rule_id == "DEL04"


# ---- Aggregate -------------------------------------------------------------

def test_run_rules_aggregates_findings(bad):
    findings = run_rules(bad)
    rule_ids = {f.rule_id for f in findings}
    assert {"DEL01", "DEL02", "DEL03"} <= rule_ids
