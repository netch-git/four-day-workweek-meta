#!/usr/bin/env python3
"""Audit manuscript/manuscript.qmd for submission readiness (stdlib only).

Checks:
  1. Unresolved placeholders (TODO, TBD, XXX)
  2. Common AI rhetoric clichés / hype wording
  3. Abstract word count against a configurable upper limit (default: 250 words)
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys


PLACEHOLDER_PATTERN = re.compile(r"\b(TODO|TBD|XXX)\b")

AI_CLICHE_PATTERNS = [
    r"\bdelve\b",
    r"\btapestry\b",
    r"\bgame[- ]changer\b",
    r"\bgroundbreaking\b",
    r"\bunprecedented\b",
    r"\bpivotal\b",
    r"\bseamless(?:ly)?\b",
    r"\bin conclusion,\s+it is clear\b",
    r"\bnot only\b.{0,80}\bbut also\b",
]


def extract_abstract_words(text: str) -> int:
    """Extract YAML abstract block and count whitespace-delimited words."""
    match = re.search(
        r"^abstract:\s*\|\s*\n((?:[ \t]+.*\n?)+)",
        text,
        flags=re.MULTILINE,
    )
    if not match:
        return 0
    abstract_text = re.sub(r"^[ \t]+", "", match.group(1), flags=re.MULTILINE)
    return len(abstract_text.split())


def audit_text(text: str, max_abstract_words: int = 250) -> list[str]:
    """Return list of audit issues found in manuscript text."""
    issues: list[str] = []

    for m in PLACEHOLDER_PATTERN.finditer(text):
        line_no = text.count("\n", 0, m.start()) + 1
        issues.append(f"Line {line_no}: unresolved placeholder '{m.group(0)}'")

    lowered = text.lower()
    for pat in AI_CLICHE_PATTERNS:
        for m in re.finditer(pat, lowered):
            line_no = lowered.count("\n", 0, m.start()) + 1
            issues.append(f"Line {line_no}: flagged rhetoric pattern '{m.group(0)}'")

    abs_words = extract_abstract_words(text)
    if abs_words > max_abstract_words:
        issues.append(
            f"Abstract word count ({abs_words}) exceeds limit ({max_abstract_words})"
        )

    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manuscript",
        type=pathlib.Path,
        default=pathlib.Path("manuscript/manuscript.qmd"),
        help="Path to manuscript.qmd",
    )
    parser.add_argument(
        "--max-abstract-words",
        type=int,
        default=250,
        help="Maximum allowed abstract word count",
    )
    args = parser.parse_args()

    if not args.manuscript.is_file():
        print(f"[ERROR] Manuscript not found: {args.manuscript}", file=sys.stderr)
        return 1

    text = args.manuscript.read_text(encoding="utf-8")
    issues = audit_text(text, max_abstract_words=args.max_abstract_words)
    abs_words = extract_abstract_words(text)
    print(f"Audited {args.manuscript} (abstract words: {abs_words}/{args.max_abstract_words})")

    if issues:
        for item in issues:
            print(f"  [ISSUE] {item}")
        return 1

    print("  [PASS] Zero placeholders, clichés, or abstract limit violations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
