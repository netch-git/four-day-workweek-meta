#!/usr/bin/env python3
"""Apply audited P1_high title/abstract screening decisions reproducibly.

Reads decisions from `config/p1_screening_decisions.yaml` (JSON-compatible YAML 1.2,
so both PyYAML and Python stdlib `json` can parse it), updates matching `P1_high`
rows in `data/processed/screening_queue_priority.csv` without dropping any rows,
and writes tracked audited log and summary CSV tables.

Usage:
  python3 src/03c_screen_p1_high.py
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
import pathlib
from typing import Any


try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None


LOG_FIELDS = [
    "rank",
    "record_id",
    "priority_score",
    "publication_year",
    "doi",
    "title",
    "venue",
    "screen_decision",
    "exclude_reason",
    "schedule_type_hint",
    "notes",
]


def load_decisions(path: pathlib.Path) -> dict[str, dict[str, str]]:
    """Load and validate P1_high screening decisions mapping keyed by record_id."""
    text = path.read_text(encoding="utf-8")
    if yaml is not None:
        payload: dict[str, Any] = yaml.safe_load(text)
    else:
        payload = json.loads(text)

    if not isinstance(payload, dict) or "decisions" not in payload:
        raise ValueError(f"Invalid decisions config format in {path}")

    decisions: dict[str, dict[str, str]] = payload["decisions"]
    if not isinstance(decisions, dict) or not decisions:
        raise ValueError(f"Empty or malformed 'decisions' section in {path}")

    for rec_id, entry in decisions.items():
        decision = str(entry.get("screen_decision", "")).strip()
        reason = str(entry.get("exclude_reason", "")).strip()
        if decision == "include":
            if reason != "":
                raise ValueError(
                    f"Record {rec_id}: 'include' must have empty exclude_reason, got {reason!r}"
                )
        elif decision == "exclude":
            if reason == "":
                raise ValueError(
                    f"Record {rec_id}: 'exclude' must have a non-empty exclude_reason"
                )
        else:
            raise ValueError(
                f"Record {rec_id}: invalid screen_decision {decision!r} (expected 'include' or 'exclude')"
            )

    return decisions


def apply_p1_decisions(
    rows: list[dict[str, str]],
    decisions: dict[str, dict[str, str]],
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Apply validated P1_high decisions onto queue rows and return (updated_rows, log_rows)."""
    p1_ids = [
        str(row.get("record_id", "")).strip()
        for row in rows
        if str(row.get("priority_tier", "")).strip() == "P1_high"
    ]
    p1_id_set = set(p1_ids)
    dec_id_set = set(decisions.keys())

    if len(p1_ids) != len(p1_id_set):
        raise ValueError("Duplicate record_id detected among P1_high rows")
    if p1_id_set != dec_id_set:
        missing_in_decisions = sorted(p1_id_set - dec_id_set)
        extra_in_decisions = sorted(dec_id_set - p1_id_set)
        raise ValueError(
            "Mismatch between P1_high rows in queue and decisions config: "
            f"missing_in_decisions={missing_in_decisions}, "
            f"extra_in_decisions={extra_in_decisions}"
        )

    updated_rows: list[dict[str, str]] = []
    log_rows: list[dict[str, str]] = []
    p1_rank = 0

    for row in rows:
        new_row = dict(row)
        rec_id = str(new_row.get("record_id", "")).strip()
        if str(new_row.get("priority_tier", "")).strip() == "P1_high":
            p1_rank += 1
            entry = decisions[rec_id]
            new_row["screen_decision"] = str(entry.get("screen_decision", "")).strip()
            new_row["exclude_reason"] = str(entry.get("exclude_reason", "")).strip()
            new_row["schedule_type_hint"] = str(entry.get("schedule_type_hint", "")).strip()
            new_row["notes"] = str(entry.get("notes", "")).strip()

            log_rows.append(
                {
                    "rank": str(p1_rank),
                    "record_id": rec_id,
                    "priority_score": str(new_row.get("priority_score", "")),
                    "publication_year": str(new_row.get("publication_year", "")),
                    "doi": str(new_row.get("doi", "")),
                    "title": str(new_row.get("title", "")),
                    "venue": str(new_row.get("venue", "")),
                    "screen_decision": new_row["screen_decision"],
                    "exclude_reason": new_row["exclude_reason"],
                    "schedule_type_hint": new_row["schedule_type_hint"],
                    "notes": new_row["notes"],
                }
            )
        updated_rows.append(new_row)

    return updated_rows, log_rows


def build_summary_rows(log_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Aggregate counts by (screen_decision, exclude_reason), include first then desc count."""
    counts = Counter(
        (row["screen_decision"], row["exclude_reason"]) for row in log_rows
    )
    items = [
        {"screen_decision": dec, "exclude_reason": reason, "count": cnt}
        for (dec, reason), cnt in counts.items()
    ]
    items.sort(
        key=lambda r: (
            0 if r["screen_decision"] == "include" else 1,
            -int(r["count"]),
            r["exclude_reason"],
        )
    )
    return items


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=pathlib.Path,
        default=pathlib.Path("data/processed/screening_queue_priority.csv"),
        help="Input prioritized screening queue CSV",
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        default=pathlib.Path("data/processed/screening_queue_priority.csv"),
        help="Output updated screening queue CSV (can match --input for in-place update)",
    )
    parser.add_argument(
        "--decisions",
        type=pathlib.Path,
        default=pathlib.Path("config/p1_screening_decisions.yaml"),
        help="Path to P1_high screening decisions config",
    )
    parser.add_argument(
        "--log-out",
        type=pathlib.Path,
        default=pathlib.Path("audited_outputs/tables/p1_high_screening_log.csv"),
        help="Output audited P1_high screening decision log CSV",
    )
    parser.add_argument(
        "--summary-out",
        type=pathlib.Path,
        default=pathlib.Path("audited_outputs/tables/p1_high_screening_summary.csv"),
        help="Output audited P1_high screening summary CSV",
    )
    args = parser.parse_args()

    if not args.input.is_file():
        raise FileNotFoundError(f"Input screening queue not found: {args.input}")

    decisions = load_decisions(args.decisions)

    with args.input.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    if not fieldnames:
        raise ValueError(f"Input CSV has no header: {args.input}")

    for col in ("screen_decision", "exclude_reason", "schedule_type_hint", "notes"):
        if col not in fieldnames:
            fieldnames.append(col)

    updated_rows, log_rows = apply_p1_decisions(rows, decisions)
    summary_rows = build_summary_rows(log_rows)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(updated_rows)

    args.log_out.parent.mkdir(parents=True, exist_ok=True)
    with args.log_out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=LOG_FIELDS)
        writer.writeheader()
        writer.writerows(log_rows)

    args.summary_out.parent.mkdir(parents=True, exist_ok=True)
    with args.summary_out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["screen_decision", "exclude_reason", "count"]
        )
        writer.writeheader()
        writer.writerows(summary_rows)

    n_inc = sum(1 for r in log_rows if r["screen_decision"] == "include")
    n_exc = sum(1 for r in log_rows if r["screen_decision"] == "exclude")
    print(f"Applied {len(log_rows)} P1_high decisions (include={n_inc}, exclude={n_exc})")
    print(f"Total rows preserved: {len(updated_rows)} -> {args.output}")
    print(f"Audited log -> {args.log_out}")
    print(f"Audited summary -> {args.summary_out}")
    for row in summary_rows:
        label = row["exclude_reason"] if row["exclude_reason"] else "(for full-text review)"
        print(f"  {row['screen_decision']:7s} | {label}: {row['count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
