#!/usr/bin/env python3
"""Score and sort deduplicated PRISMA records for faster human screening.

PRISMA 2020 compliance:
  - NO records are dropped. Every row from prisma_screening_pool.csv is kept.
  - Adds transparent integer `priority_score` and `priority_tier` columns so
    reviewers can inspect core 4-day workweek / work-time reduction trials first.

Usage:
  python3 src/03b_prioritize_screening.py
"""

from __future__ import annotations

import argparse
import pathlib
import re

import pandas as pd


CORE_TITLE_PATTERNS = [
    r"\bfour[- ]day work ?week\b",
    r"\b4[- ]day work ?week\b",
    r"\bfour[- ]day week\b",
    r"\b4[- ]day week\b",
    r"\bwork[- ]?time reduction\b",
    r"\bworking[- ]?time reduction\b",
    r"\breduced working hours\b",
    r"\bshorter working (?:hours|week)\b",
    r"\bcompressed work ?week\b",
    r"\b100-80-100\b",
]

POLICY_DESIGN_PATTERNS = [
    r"\btrial\b",
    r"\bintervention\b",
    r"\bpilot\b",
    r"\bquasi[- ]?experiment",
    r"\brandomi[sz]ed\b",
    r"\bdifference[- ]in[- ]differences\b",
    r"\bpre[- ]?post\b",
    r"\blongitudinal\b",
    r"\borgani[sz]ational\b",
    r"\bemployee(?:s)?\b",
    r"\bworker(?:s)?\b",
    r"\bworkplace\b",
]

OUTCOME_PATTERNS = [
    r"\bwell[- ]?being\b",
    r"\bburnout\b",
    r"\bjob satisfaction\b",
    r"\bproductivity\b",
    r"\bturnover\b",
    r"\bmental health\b",
    r"\bfatigue\b",
    r"\bsleep\b",
    r"\bstress\b",
    r"\bwork[- ]life balance\b",
]

# Contexts where "reduced working hours" frequently appears as a non-policy confound.
NOISE_CONTEXT_PATTERNS = [
    r"\bcancer\b",
    r"\bchemotherapy\b",
    r"\belectricity\b",
    r"\bblackout\b",
    r"\bload[- ]?shedding\b",
    r"\bstroke\b",
    r"\bepilep",
    r"\bdialysis\b",
    r"\bcovid[- ]?19 lockdown\b",
    r"\bfurlough\b",
]


def _count_hits(text: str, patterns: list[str]) -> int:
    return sum(1 for pat in patterns if re.search(pat, text))


def score_record(title: str, abstract: str) -> tuple[int, str, str]:
    """Return (priority_score, priority_tier, score_reason) for one record."""
    t_low = (title or "").lower()
    a_low = (abstract or "").lower()
    blob = f"{t_low} {a_low}"

    score = 0
    reasons: list[str] = []

    title_core = _count_hits(t_low, CORE_TITLE_PATTERNS)
    if title_core:
        score += 5 * title_core
        reasons.append(f"title_core={title_core}")

    abs_core = _count_hits(a_low, CORE_TITLE_PATTERNS)
    if abs_core:
        score += min(3, abs_core)
        reasons.append(f"abs_core={abs_core}")

    design_hits = _count_hits(blob, POLICY_DESIGN_PATTERNS)
    if design_hits:
        score += min(4, design_hits)
        reasons.append(f"design={design_hits}")

    outcome_hits = _count_hits(blob, OUTCOME_PATTERNS)
    if outcome_hits:
        score += min(4, outcome_hits)
        reasons.append(f"outcome={outcome_hits}")

    noise_hits = _count_hits(t_low, NOISE_CONTEXT_PATTERNS)
    if noise_hits and title_core == 0:
        score -= 4 * noise_hits
        reasons.append(f"non_policy_title_hint=-{4 * noise_hits}")

    if score >= 10:
        tier = "P1_high"
    elif score >= 6:
        tier = "P2_medium"
    elif score >= 3:
        tier = "P3_check"
    else:
        tier = "P4_low"

    return score, tier, ";".join(reasons)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=pathlib.Path,
        default=pathlib.Path("data/processed/prisma_screening_pool.csv"),
        help="Input deduplicated PRISMA screening pool CSV",
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        default=pathlib.Path("data/processed/screening_queue_priority.csv"),
        help="Output prioritized screening queue CSV",
    )
    parser.add_argument(
        "--summary",
        type=pathlib.Path,
        default=pathlib.Path("audited_outputs/tables/screening_priority_summary.csv"),
        help="Output audited tier count summary CSV",
    )
    args = parser.parse_args()

    if not args.input.is_file():
        raise FileNotFoundError(f"Input screening pool not found: {args.input}")

    df = pd.read_csv(args.input)
    scores = [
        score_record(str(t) if pd.notna(t) else "", str(a) if pd.notna(a) else "")
        for t, a in zip(df["title"], df["abstract"])
    ]
    df["priority_score"] = [s[0] for s in scores]
    df["priority_tier"] = [s[1] for s in scores]
    df["score_reason"] = [s[2] for s in scores]

    df = df.sort_values(
        by=["priority_score", "publication_year"],
        ascending=[False, False],
    ).reset_index(drop=True)

    # Preserve existing human or scripted screening annotations if output already exists.
    annotation_cols = ("screen_decision", "exclude_reason", "schedule_type_hint", "notes")
    if args.output.is_file():
        existing = pd.read_csv(args.output, dtype=str).fillna("")
        if "record_id" in existing.columns and "record_id" in df.columns:
            existing_map = existing.drop_duplicates(subset=["record_id"]).set_index("record_id")
            for col in annotation_cols:
                if col not in existing_map.columns:
                    continue
                if col not in df.columns:
                    df[col] = ""
                else:
                    df[col] = df[col].fillna("").astype(str)
                carried = df["record_id"].astype(str).map(existing_map[col]).fillna("")
                df[col] = [
                    prev if prev != "" else cur
                    for cur, prev in zip(df[col], carried)
                ]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)

    summary = (
        df.groupby("priority_tier", as_index=False)
        .size()
        .rename(columns={"size": "count"})
        .sort_values("priority_tier")
    )
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(args.summary, index=False)

    print(f"Prioritized {len(df)} records (0 dropped) -> {args.output}")
    print(f"Tier summary -> {args.summary}")
    for _, row in summary.iterrows():
        print(f"  {row['priority_tier']}: {row['count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
