#!/usr/bin/env python3
"""Build reproducible, audited Hedges' g dataset from verified primary statistics.

Reads `config/extracted_primary_stats.yaml`, computes exact Hedges' g and sampling
variance v_i (with pre-post correlation r = 0.50 primary and r in {0.30, 0.70}
sensitivity columns), and writes:
  - data/processed/coded_studies.csv (gitignored; R input)
  - audited_outputs/tables/included_studies_table.csv (tracked; Table 1 source)
  - audited_outputs/tables/effect_sizes_audited.csv (tracked; full audit trail)
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import pathlib
from typing import Any


try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None


CHINN_FACTOR = math.sqrt(3.0) / math.pi  # 0.5513288954...


def hedges_j(df: float) -> float:
    """Exact approximation of Hedges' small-sample correction factor J(df)."""
    if df <= 1.0:
        return 1.0
    return 1.0 - (3.0 / (4.0 * df - 1.0))


def pool_two_subgroups(g1: list[float], g2: list[float]) -> tuple[float, float, float]:
    """Pool (mean, sd, n) of two disjoint subgroups exactly."""
    m1, s1, n1 = g1
    m2, s2, n2 = g2
    n_tot = n1 + n2
    m_tot = (n1 * m1 + n2 * m2) / n_tot
    ss_within = (n1 - 1.0) * s1 * s1 + (n2 - 1.0) * s2 * s2
    ss_between = n1 * (m1 - m_tot) ** 2 + n2 * (m2 - m_tot) ** 2
    s_tot = math.sqrt((ss_within + ss_between) / (n_tot - 1.0))
    return m_tot, s_tot, n_tot


def compute_d_ppc2(
    m_t_pre: float, sd_t_pre: float, n_t: float,
    m_t_post: float, sd_t_post: float,
    m_c_pre: float, sd_c_pre: float, n_c: float,
    m_c_post: float, sd_c_post: float,
    r: float = 0.50,
) -> tuple[float, float, str]:
    """Morris (2008) d_ppc2 controlled pretest-posttest standardized mean difference."""
    df = n_t + n_c - 2.0
    sd_pre_pool = math.sqrt(((n_t - 1.0) * sd_t_pre**2 + (n_c - 1.0) * sd_c_pre**2) / df)
    j = hedges_j(df)
    g = j * ((m_t_post - m_t_pre) - (m_c_post - m_c_pre)) / sd_pre_pool
    # Morris (2008) Eq. 25 sampling variance approximation
    vi = 2.0 * (1.0 - r) * (j**2) * ((n_t + n_c) / (n_t * n_c)) * (df / max(df - 2.0, 1.0)) + (g**2) / (2.0 * df)
    return g, vi, f"Morris_2008_dppc2(r={r:.2f})"


def compute_paired_smc(
    m_pre: float, sd_pre: float, m_post: float, sd_post: float, n: float, r: float = 0.50
) -> tuple[float, float, str]:
    """Becker (1988) standardized mean change using pretest SD (SMCR)."""
    df = n - 1.0
    j = hedges_j(df)
    g = j * (m_post - m_pre) / sd_pre
    vi = (2.0 * (1.0 - r) / n) + (g**2) / (2.0 * n)
    return g, vi, f"Becker_1988_SMCR(r={r:.2f})"


def compute_ratio_ci_to_g(ratio: float, ci_lb: float, ci_ub: float) -> tuple[float, float, str]:
    """Chinn (2000) log(OR/RR) -> Hedges' g conversion via sqrt(3)/pi."""
    ln_r = math.log(ratio)
    se_ln = (math.log(ci_ub) - math.log(ci_lb)) / (2.0 * 1.959964)
    g = ln_r * CHINN_FACTOR
    vi = (se_ln * CHINN_FACTOR) ** 2
    return g, vi, "Chinn_2000_logRatio_CI"


def compute_effect(item: dict[str, Any], r: float = 0.50) -> tuple[float, float, str]:
    """Compute sign-aligned (g, vi, formula) for one extracted record."""
    method = item["calc_method"]
    sign = float(item["direction_sign"])

    if method == "d_ppc2":
        g, vi, f_lbl = compute_d_ppc2(
            item["m_t_pre"], item["sd_t_pre"], item["n_t"],
            item["m_t_post"], item["sd_t_post"],
            item["m_c_pre"], item["sd_c_pre"], item["n_c"],
            item["m_c_post"], item["sd_c_post"],
            r=r,
        )
    elif method == "d_ppc2_pooled_sex":
        mt0, st0, nt = pool_two_subgroups(item["t_pre_w"], item["t_pre_m"])
        mt1, st1, _ = pool_two_subgroups(item["t_post_w"], item["t_post_m"])
        mc0, sc0, nc = pool_two_subgroups(item["c_pre_w"], item["c_pre_m"])
        mc1, sc1, _ = pool_two_subgroups(item["c_post_w"], item["c_post_m"])
        g, vi, f_lbl = compute_d_ppc2(mt0, st0, nt, mt1, st1, mc0, sc0, nc, mc1, sc1, r=r)
        f_lbl = f"PooledSex+{f_lbl}"
    elif method == "b_ci_to_d_paired":
        se = (item["ci_ub"] - item["ci_lb"]) / (2.0 * 1.959964)
        t_val = item["b_val"] / se
        n = float(item["n_total"])
        j = hedges_j(n - 1.0)
        g = j * t_val / math.sqrt(n)
        vi = (1.0 / n) + (g**2) / (2.0 * n)
        f_lbl = "B_95CI_to_paired_g"
    elif method == "ratio_ci_to_g":
        g, vi, f_lbl = compute_ratio_ci_to_g(item["ratio"], item["ci_lb"], item["ci_ub"])
    elif method == "adj_means_mse":
        sd_resid = math.sqrt(item["mse"])
        n1, n2 = float(item["n_t"]), float(item["n_c"])
        df = n1 + n2 - 2.0
        j = hedges_j(df)
        g = j * (item["m_t"] - item["m_c"]) / sd_resid
        vi = ((n1 + n2) / (n1 * n2)) + (g**2) / (2.0 * df)
        f_lbl = "ANCOVA_adj_means_MSE"
    elif method == "paired_pre_post":
        g, vi, f_lbl = compute_paired_smc(
            item["m_pre"], item["sd_pre"], item["m_post"], item["sd_post"], item["n"], r=r
        )
    elif method == "two_group_ci":
        n1, n2 = float(item["n_t"]), float(item["n_c"])
        sd1 = math.sqrt(n1) * (item["ci_t_ub"] - item["ci_t_lb"]) / (2.0 * 1.959964)
        sd2 = math.sqrt(n2) * (item["ci_c_ub"] - item["ci_c_lb"]) / (2.0 * 1.959964)
        df = n1 + n2 - 2.0
        sd_p = math.sqrt(((n1 - 1.0) * sd1**2 + (n2 - 1.0) * sd2**2) / df)
        j = hedges_j(df)
        g = j * (item["m_t"] - item["m_c"]) / sd_p
        vi = ((n1 + n2) / (n1 * n2)) + (g**2) / (2.0 * df)
        f_lbl = "TwoGroup_95CI_to_g"
    elif method == "did_se_sd":
        g = item["est"] / item["sd_outcome"]
        se_g = item["se"] / item["sd_outcome"]
        vi = se_g**2
        f_lbl = "DID_est_SE_over_SD"
    elif method == "did_ci_sd":
        se = (item["ci_ub"] - item["ci_lb"]) / (2.0 * 1.959964)
        g = item["est"] / item["sd_outcome"]
        se_g = se / item["sd_outcome"]
        vi = se_g**2
        f_lbl = "DID_est_95CI_over_SD"
    elif method == "two_by_two_or":
        a, b, c, d = float(item["a"]), float(item["b"]), float(item["c"]), float(item["d"])
        ln_or = math.log((a * d) / (b * c))
        se_ln = math.sqrt(1.0 / a + 1.0 / b + 1.0 / c + 1.0 / d)
        g = ln_or * CHINN_FACTOR
        vi = (se_ln * CHINN_FACTOR) ** 2
        f_lbl = "Chinn_2000_2x2_OR"
    else:
        raise ValueError(f"Unsupported calc_method: {method}")

    return sign * g, vi, f_lbl


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=pathlib.Path, default=pathlib.Path("config/extracted_primary_stats.yaml"))
    parser.add_argument("--out-coded", type=pathlib.Path, default=pathlib.Path("data/processed/coded_studies.csv"))
    parser.add_argument("--out-studies", type=pathlib.Path, default=pathlib.Path("audited_outputs/tables/included_studies_table.csv"))
    parser.add_argument("--out-audit", type=pathlib.Path, default=pathlib.Path("audited_outputs/tables/effect_sizes_audited.csv"))
    args = parser.parse_args()

    text = args.config.read_text(encoding="utf-8")
    payload = yaml.safe_load(text) if yaml is not None else json.loads(text)
    items = payload["effect_sizes"]

    rows: list[dict[str, Any]] = []
    for it in items:
        g50, v50, formula = compute_effect(it, r=0.50)
        g30, v30, _ = compute_effect(it, r=0.30)
        g70, v70, _ = compute_effect(it, r=0.70)
        rows.append({
            "es_id": it["es_id"],
            "study_id": it["study_id"],
            "trial_cluster_id": it["trial_cluster_id"],
            "doi": it["doi"],
            "authors": it["authors"],
            "year": it["year"],
            "country_name": it["country_name"],
            "iso3_country_code": it["iso3_country_code"],
            "data_collection_year": it["data_collection_year"],
            "study_design": it["study_design"],
            "selection_type": it["selection_type"],
            "schedule_type": it["schedule_type"],
            "pay_maintained": it["pay_maintained"],
            "hours_before_weekly": it["hours_before_weekly"],
            "hours_after_weekly": it["hours_after_weekly"],
            "hours_cut_weekly": it["hours_cut_weekly"],
            "follow_up_months": it["follow_up_months"],
            "outcome_domain": it["outcome_domain"],
            "outcome_measure": it["outcome_measure"],
            "outcome_source": it["outcome_source"],
            "hedges_g": round(g50, 5),
            "hedges_g_var": round(v50, 6),
            "hedges_g_se": round(math.sqrt(v50), 5),
            "hedges_g_r30": round(g30, 5),
            "hedges_g_var_r30": round(v30, 6),
            "hedges_g_r70": round(g70, 5),
            "hedges_g_var_r70": round(v70, 6),
            "formula": formula,
            "source_provenance": it["source_provenance"],
        })

    # Write coded_studies.csv (R meta-analysis input)
    args.out_coded.parent.mkdir(parents=True, exist_ok=True)
    with args.out_coded.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # Write full audited effect-size table
    args.out_audit.parent.mkdir(parents=True, exist_ok=True)
    with args.out_audit.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # Write study-level summary table (Table 1)
    by_study: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_study.setdefault(r["study_id"], []).append(r)

    study_rows = []
    for sid, grp in by_study.items():
        first = grp[0]
        domains = sorted(set(x["outcome_domain"] for x in grp))
        sources = sorted(set(x["outcome_source"] for x in grp))
        study_rows.append({
            "study_id": sid,
            "trial_cluster_id": first["trial_cluster_id"],
            "authors": first["authors"],
            "year": first["year"],
            "doi": first["doi"],
            "country_iso3": first["iso3_country_code"],
            "data_year": first["data_collection_year"],
            "study_design": first["study_design"],
            "selection_type": first["selection_type"],
            "schedule_type": first["schedule_type"],
            "pay_maintained": first["pay_maintained"],
            "hours_before_to_after": f"{first['hours_before_weekly']}->{first['hours_after_weekly']}",
            "hours_cut_weekly": first["hours_cut_weekly"],
            "follow_up_months_max": max(int(x["follow_up_months"]) for x in grp),
            "outcome_domains": ";".join(domains),
            "outcome_sources": ";".join(sources),
            "k_effects": len(grp),
        })

    args.out_studies.parent.mkdir(parents=True, exist_ok=True)
    with args.out_studies.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(study_rows[0].keys()))
        w.writeheader()
        w.writerows(study_rows)

    clusters = len(set(r["trial_cluster_id"] for r in rows))
    print(f"Built {len(rows)} audited effect sizes across {len(study_rows)} reports ({clusters} independent trial clusters)")
    for r in rows:
        print(f"  {r['es_id']} | {r['schedule_type']:14s} | {r['outcome_domain']:26s} | {r['outcome_source']:13s} | g={r['hedges_g']:+.3f} (SE={r['hedges_g_se']:.3f}) | {r['study_id']} - {r['outcome_measure'][:38]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
