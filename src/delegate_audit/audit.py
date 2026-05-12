"""High-level audit functions: file -> findings, path -> reports."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from delegate_audit.rules import Finding, run_rules


DEFAULT_PATTERNS: tuple[str, ...] = ("SKILL.md", "*.skill.md")


@dataclass
class FileReport:
    """All findings for a single file."""

    path: Path
    findings: list[Finding] = field(default_factory=list)

    @property
    def has_high(self) -> bool:
        return any(f.severity == "high" for f in self.findings)

    @property
    def has_any(self) -> bool:
        return bool(self.findings)

    def to_dict(self) -> dict:
        return {
            "path": str(self.path),
            "findings": [f.to_dict() for f in self.findings],
        }


def audit_file(path: Path) -> FileReport:
    """Run all rules against a single file."""
    text = path.read_text(encoding="utf-8")
    findings = run_rules(text)
    return FileReport(path=path, findings=findings)


def _discover(root: Path, patterns: Iterable[str]) -> list[Path]:
    """Find all skill files under root matching any of patterns."""
    if root.is_file():
        return [root]

    seen: set[Path] = set()
    for pattern in patterns:
        for hit in root.rglob(pattern):
            if hit.is_file():
                seen.add(hit.resolve())
    return sorted(seen)


def audit_path(
    root: Path,
    patterns: Iterable[str] = DEFAULT_PATTERNS,
) -> list[FileReport]:
    """Audit every matching file under root."""
    files = _discover(root, patterns)
    return [audit_file(p) for p in files]
