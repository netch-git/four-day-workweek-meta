#!/usr/bin/env python3
"""03g_audit_p3_p4_sample.py

Validate rule-based priority triage (P3_check + P4_low, n = 1,082 excluded) via
stratified random audit (n = 50 P3_check + n = 50 P4_low, random_state = 42).
Reads verified manual audit labels from config/p3_p4_audit_sample.yaml and
computes empirical false-negative rates with exact 95% Clopper-Pearson CIs.

Outputs:
  - audited_outputs/tables/p3_p4_false_negative_audit.csv
  - audited_outputs/tables/p3_p4_audit_summary.csv
"""

from __future__ import annotations

import csv
import pathlib
import pandas as pd
import yaml
from scipy.stats import beta

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
QUEUE_PATH = REPO_ROOT / "data" / "processed" / "screening_queue_priority.csv"
CONFIG_PATH = REPO_ROOT / "config" / "p3_p4_audit_sample.yaml"
OUT_DETAIL = REPO_ROOT / "audited_outputs" / "tables" / "p3_p4_false_negative_audit.csv"
OUT_SUMMARY = REPO_ROOT / "audited_outputs" / "tables" / "p3_p4_audit_summary.csv"


def clopper_pearson_95(k: int, n: int) -> tuple[float, float]:
    """Exact two-sided 95% Clopper-Pearson binomial confidence interval (%)."""
    if n == 0:
        return 0.0, 0.0
    alpha = 0.05
    lo = 0.0 if k == 0 else float(beta.ppf(alpha / 2.0, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1.0 - alpha / 2.0, k + 1, n - k))
    return round(100.0 * lo, 2), round(100.0 * hi, 2)


def main() -> None:
    OUT_DETAIL.parent.mkdir(parents=True, exist_ok=True)
    cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    seed = int(cfg["metadata"]["random_seed"])
    n_per_tier = int(cfg["metadata"]["n_per_tier"])
    decisions = cfg["decisions"]

    df = pd.read_csv(QUEUE_PATH)
    s3 = df[df["priority_tier"] == "P3_check"].reset_index(drop=True).sample(n=n_per_tier, random_state=seed)
    s4 = df[df["priority_tier"] == "P4_low"].reset_index(drop=True).sample(n=n_per_tier, random_state=seed)
    sampled = pd.concat([s3, s4], ignore_index=True)

    detail_rows = []
    for _, r in sampled.iterrows():
        rid = str(r["record_id"])
        if rid not in decisions:
            raise KeyError(f"Missing manual audit decision for sampled record {rid}")
        d = decisions[rid]
        detail_rows.append([
            rid,
            str(r["priority_tier"]),
            int(r["publication_year"]) if pd.notna(r["publication_year"]) else "",
            str(r["doi"]) if pd.notna(r["doi"]) else "",
            str(r["title"])[:160],
            d["audit_decision"],
            d["reason"],
            d.get("notes", ""),
        ])

    with OUT_DETAIL.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["record_id", "priority_tier", "publication_year", "doi", "title", "audit_decision", "reason", "notes"])
        w.writerows(detail_rows)

    summary_rows = []
    for label, subset in [
        ("P3_check", [x for x in detail_rows if x[1] == "P3_check"]),
        ("P4_low", [x for x in detail_rows if x[1] == "P4_low"]),
        ("Combined_P3_P4", detail_rows),
    ]:
        n = len(subset)
        n_open_missed = sum(1 for x in subset if x[5] == "eligible_extractable")
        n_borderline_pw = sum(1 for x in subset if x[5] == "borderline_paywall_excluded")
        n_any_flagged = n_open_missed + n_borderline_pw
        lo_open, hi_open = clopper_pearson_95(n_open_missed, n)
        lo_any, hi_any = clopper_pearson_95(n_any_flagged, n)
        summary_rows.append([
            label, n, n_open_missed, round(100.0 * n_open_missed / n, 2), lo_open, hi_open,
            n_borderline_pw, n_any_flagged, round(100.0 * n_any_flagged / n, 2), lo_any, hi_any,
        ])

    with OUT_SUMMARY.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([
            "tier", "n_audited", "n_eligible_extractable_missed", "fn_rate_extractable_pct",
            "ci95_extractable_lb_pct", "ci95_extractable_ub_pct",
            "n_borderline_paywall_excluded", "n_any_candidate_flagged", "fn_rate_any_pct",
            "ci95_any_lb_pct", "ci95_any_ub_pct"
        ])
        w.writerows(summary_rows)

    print(f"[DONE] Wrote {OUT_DETAIL} ({len(detail_rows)} rows) and {OUT_SUMMARY}")
    for row in summary_rows:
        print(f"       {row[0]:15s} | n={row[1]} | extractable_missed={row[2]} ({row[3]:.1f}%, 95% CI [{row[4]:.1f}, {row[5]:.1f}]) | borderline_paywall={row[6]} ({row[8]:.1f}% any)")


if __name__ == "__main__":
    main()
