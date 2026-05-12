"""delegate-audit CLI."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from delegate_audit import __version__
from delegate_audit.audit import DEFAULT_PATTERNS, FileReport, audit_path

SEV_ORDER = {"high": 0, "medium": 1, "low": 2}
SEV_COLOR = {
    "high": "\033[31m",
    "medium": "\033[33m",
    "low": "\033[36m",
}
RESET = "\033[0m"


def _supports_color(stream) -> bool:
    return hasattr(stream, "isatty") and stream.isatty()


def _format_text(reports: list[FileReport], color: bool) -> str:
    lines: list[str] = []
    total = 0
    files_with_findings = 0

    for report in reports:
        if not report.has_any:
            continue
        files_with_findings += 1
        lines.append(f"\n{report.path}")
        sorted_findings = sorted(
            report.findings, key=lambda f: SEV_ORDER.get(f.severity, 99)
        )
        for f in sorted_findings:
            total += 1
            sev = f.severity.upper().ljust(6)
            if color:
                sev_colored = f"{SEV_COLOR.get(f.severity, '')}{sev}{RESET}"
            else:
                sev_colored = sev
            line_ref = f":{f.line}" if f.line else ""
            lines.append(f"  [{f.rule_id}] {sev_colored} {f.message}{line_ref}")

    if not lines:
        lines.append("OK: no DELEGATE-52 findings.")
    else:
        lines.append(
            f"\n{total} finding(s) across {files_with_findings}/{len(reports)} file(s)."
        )
    return "\n".join(lines)


def _format_json(reports: list[FileReport]) -> str:
    return json.dumps(
        {"reports": [r.to_dict() for r in reports]},
        indent=2,
        ensure_ascii=False,
    )


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="delegate-audit",
        description=(
            "Audit Claude Code Skills and multi-step LLM pipelines against the "
            "four DELEGATE-52 hygiene rules."
        ),
    )
    p.add_argument(
        "path",
        nargs="?",
        default=".",
        help="File or directory to audit (default: current dir).",
    )
    p.add_argument(
        "--pattern",
        action="append",
        default=None,
        metavar="GLOB",
        help=(
            "Glob pattern for skill files (repeatable). "
            f"Default: {', '.join(DEFAULT_PATTERNS)}."
        ),
    )
    p.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Emit findings as JSON.",
    )
    p.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero on any finding (default: only on high severity).",
    )
    p.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress text output (still sets exit code).",
    )
    p.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI color in text output.",
    )
    p.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    root = Path(args.path).expanduser()
    if not root.exists():
        parser.error(f"path not found: {root}")

    patterns = tuple(args.pattern) if args.pattern else DEFAULT_PATTERNS
    reports = audit_path(root, patterns)

    if not reports:
        if not args.quiet:
            print(f"No files matching {patterns} under {root}.", file=sys.stderr)
        return 0

    if args.as_json:
        print(_format_json(reports))
    elif not args.quiet:
        color = not args.no_color and _supports_color(sys.stdout)
        print(_format_text(reports, color=color))

    any_high = any(r.has_high for r in reports)
    any_finding = any(r.has_any for r in reports)

    if args.strict and any_finding:
        return 1
    if any_high:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
