"""The four DELEGATE-52 hygiene rules, each as a pure function over text.

Reference: Microsoft Research, DELEGATE-52 (Laban et al. 2026, arXiv:2604.15597).
Each rule returns a list of Finding dicts. Empty list = pass.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

# ---------------------------------------------------------------------------
# Tunables -- keep these in one place so users can override via config later.
# ---------------------------------------------------------------------------

MAX_SERIAL_HOPS_BEFORE_DIFF_CHECK = 5
MAX_SKILL_BODY_LINES = 200

PHASE_MARKER_RE = re.compile(
    r"^#{1,4}\s+(?:phase|schritt|step|stage)\s*\d+\b",
    re.IGNORECASE | re.MULTILINE,
)

DIFF_CHECK_MARKERS = (
    "diff-check",
    "diff check",
    "verify-step",
    "verify step",
    "sensitivity-check",
    "quality-gate",
    "quality gate",
    "gate",
    "transkript-diff",
)

SOURCE_TAG_HINTS = (
    "source-tag",
    "source tag",
    "quellen-tag",
    "quellen tag",
    "[q1]",
    "[q2]",
    "[mm:ss]",
    "[hh:mm]",
    "[timestamp]",
    "id=\"quelle-",
    "href=\"#quelle-",
    "retrieval",
)

CONTEXT_ROT_HINTS = (
    "memory-index",
    "memory.md",
    "feedback_",
    "<200 zeilen",
    "kompakt",
)


@dataclass(frozen=True)
class Finding:
    """A single rule violation."""

    rule_id: str
    severity: str  # "high" | "medium" | "low"
    message: str
    line: int | None = None

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "message": self.message,
            "line": self.line,
        }


# ---------------------------------------------------------------------------
# Rule 1 -- Pipeline-Length-Audit
# ---------------------------------------------------------------------------

def rule_pipeline_length(text: str) -> list[Finding]:
    """Flag skills with more than N serial LLM hops without diff-checks."""
    phases = [(m.start(), m.group()) for m in PHASE_MARKER_RE.finditer(text)]
    hop_count = len(phases)

    if hop_count == 0:
        return []

    lower = text.lower()
    diff_check_present = any(marker in lower for marker in DIFF_CHECK_MARKERS)

    findings: list[Finding] = []
    if hop_count > MAX_SERIAL_HOPS_BEFORE_DIFF_CHECK and not diff_check_present:
        findings.append(
            Finding(
                rule_id="DEL01",
                severity="high",
                message=(
                    f"Pipeline has {hop_count} serial hops but no diff-check marker "
                    f"(diff-check/verify-step/gate). DELEGATE-52 shows drift compounds "
                    f"past ~5 hops; insert explicit between-phase checks."
                ),
            )
        )
    elif hop_count > MAX_SERIAL_HOPS_BEFORE_DIFF_CHECK:
        findings.append(
            Finding(
                rule_id="DEL01",
                severity="medium",
                message=(
                    f"Pipeline has {hop_count} serial hops. Diff-check markers are "
                    f"present -- confirm each long stretch is gated."
                ),
            )
        )
    return findings


# ---------------------------------------------------------------------------
# Rule 2 -- Retrieval-not-Round-Trip
# ---------------------------------------------------------------------------

def rule_retrieval_not_round_trip(text: str) -> list[Finding]:
    """Flag skills that pass LLM paraphrases between phases instead of source refs."""
    phases = list(PHASE_MARKER_RE.finditer(text))
    if len(phases) < 2:
        # Single-phase skills do not have hop-handoffs.
        return []

    lower = text.lower()
    has_source_anchor = any(hint in lower for hint in SOURCE_TAG_HINTS)
    if has_source_anchor:
        return []

    return [
        Finding(
            rule_id="DEL02",
            severity="high",
            message=(
                "Multi-phase skill has no source-anchor convention "
                "(e.g. [Q1] outline tags, [mm:ss] transcript timestamps, "
                "id=\"quelle-N\" anchors). Phases will paraphrase prior "
                "LLM output -- DELEGATE-52 round-trip drift."
            ),
        )
    ]


# ---------------------------------------------------------------------------
# Rule 3 -- Mandatory diff-checks at phase boundaries
# ---------------------------------------------------------------------------

def rule_diff_checks_present(text: str) -> list[Finding]:
    """Flag multi-phase skills with no diff-check / verify-step between phases."""
    phases = list(PHASE_MARKER_RE.finditer(text))
    if len(phases) < 3:
        return []

    lower = text.lower()
    diff_check_present = any(marker in lower for marker in DIFF_CHECK_MARKERS)

    if diff_check_present:
        return []

    return [
        Finding(
            rule_id="DEL03",
            severity="high",
            message=(
                f"{len(phases)}-phase skill has no diff-check / verify-step / gate. "
                "DELEGATE-52 rule 3: every LLM-producing phase needs a verify-step "
                "against its predecessor (preferably a small script, not another LLM hop)."
            ),
        )
    ]


# ---------------------------------------------------------------------------
# Rule 4 -- Context Rot (skill body length)
# ---------------------------------------------------------------------------

def rule_context_rot(text: str) -> list[Finding]:
    """Flag oversized SKILL.md bodies that will dilute the model context."""
    lines = text.splitlines()
    n = len(lines)

    if n <= MAX_SKILL_BODY_LINES:
        return []

    lower = text.lower()
    delegates_to_memory = any(hint in lower for hint in CONTEXT_ROT_HINTS)

    severity = "medium" if delegates_to_memory else "high"
    suffix = (
        " Detail-knowledge is referenced into Memory/feedback files -- "
        "consider shrinking the SKILL.md core further."
        if delegates_to_memory
        else " Move convention details into referenced Memory/feedback files; "
        "keep the SKILL.md essence-only."
    )

    return [
        Finding(
            rule_id="DEL04",
            severity=severity,
            message=(
                f"Skill body is {n} lines (limit {MAX_SKILL_BODY_LINES}). "
                "DELEGATE-52 rule 4 (Chroma Context Rot 2025): long contexts "
                "linearly increase hallucination." + suffix
            ),
        )
    ]


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

ALL_RULES: tuple = (
    rule_pipeline_length,
    rule_retrieval_not_round_trip,
    rule_diff_checks_present,
    rule_context_rot,
)


def run_rules(text: str, rules: Iterable = ALL_RULES) -> list[Finding]:
    """Run every rule on text and concatenate findings."""
    findings: list[Finding] = []
    for rule in rules:
        findings.extend(rule(text))
    return findings
