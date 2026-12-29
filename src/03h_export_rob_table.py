#!/usr/bin/env python3
"""03h_export_rob_table.py

Validate config/risk_of_bias_assessments.yaml against included_studies_table.csv
and export:
  - audited_outputs/tables/risk_of_bias_table.csv
  - audited_outputs/tables/risk_of_bias_summary.csv
"""

from __future__ import annotations

import csv
import pathlib
from collections import Counter
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG_PATH = REPO_ROOT / "config" / "risk_of_bias_assessments.yaml"
INC_PATH = REPO_ROOT / "audited_outputs" / "tables" / "included_studies_table.csv"
OUT_TABLE = REPO_ROOT / "audited_outputs" / "tables" / "risk_of_bias_table.csv"
OUT_SUMMARY = REPO_ROOT / "audited_outputs" / "tables" / "risk_of_bias_summary.csv"


def main() -> None:
    OUT_TABLE.parent.mkdir(parents=True, exist_ok=True)
    cfg = yaml.safe_load(CFG_PATH.read_text(encoding="utf-8"))
    items = cfg["assessments"]

    with INC_PATH.open(encoding="utf-8", newline="") as fh:
        inc_ids = {r["study_id"] for r in csv.DictReader(fh)}
    rob_ids = {it["study_id"] for it in items}
    if inc_ids != rob_ids:
        raise ValueError(f"RoB study_id mismatch: missing={inc_ids - rob_ids}, extra={rob_ids - inc_ids}")

    cols = [
        "study_id", "trial_cluster_id", "schedule_type", "rob_tool",
        "d1_label", "d1", "d2_label", "d2", "d3_label", "d3",
        "d4_label", "d4", "d5_label", "d5", "d6_label", "d6", "d7_label", "d7",
        "overall_rob", "rob_tier", "rationale",
    ]
    with OUT_TABLE.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for it in items:
            w.writerow([it.get(c, "") for c in cols])

    summary_counts = Counter((it["rob_tool"], it["overall_rob"], it["rob_tier"]) for it in items)
    with OUT_SUMMARY.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["rob_tool", "overall_rob", "rob_tier", "n_studies"])
        for (tool, rating, tier), cnt in sorted(summary_counts.items()):
            w.writerow([tool, rating, tier, cnt])

    tier_counts = Counter(it["rob_tier"] for it in items)
    sch_tier = Counter((it["schedule_type"], it["rob_tier"]) for it in items)
    print(f"[DONE] Wrote {OUT_TABLE} ({len(items)} rows) and {OUT_SUMMARY}")
    print(f"       By tier: {dict(tier_counts)}")
    print(f"       By schedule x tier: {dict(sch_tier)}")


if __name__ == "__main__":
    main()
