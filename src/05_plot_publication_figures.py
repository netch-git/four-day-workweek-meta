#!/usr/bin/env python3
"""05_plot_publication_figures.py

Generate five 300 DPI publication-grade figures using the Okabe-Ito
colorblind-safe palette, reading strictly from audited_outputs/tables/*.csv
and data/processed/coded_studies.csv:
  1. audited_outputs/figures/fig1_prisma_flow.png
  2. audited_outputs/figures/fig2_forest_schedule_split.png
  3. audited_outputs/figures/fig3_moderator_subgroups.png
  4. audited_outputs/figures/fig4_oecd_eurostat_metareg.png
  5. audited_outputs/figures/fig5_funnel_and_loo.png
"""

from __future__ import annotations

import pathlib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
TABLES = REPO_ROOT / "audited_outputs" / "tables"
FIGS = REPO_ROOT / "audited_outputs" / "figures"
CODED = REPO_ROOT / "data" / "processed" / "coded_studies.csv"

# Okabe-Ito colorblind-safe palette
COL_HR = "#0072B2"       # Blue: Hour reduction
COL_COMP = "#D55E00"     # Vermilion: Compressed
COL_GREEN = "#009E73"    # Bluish green
COL_SKY = "#56B4E9"      # Sky blue
COL_PURPLE = "#CC79A7"   # Reddish purple
COL_GRAY = "#4D4D4D"     # Dark gray
COL_LIGHT = "#F2F4F7"
COL_BORDER = "#2C3E50"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "axes.edgecolor": "#444444",
    "axes.linewidth": 0.8,
    "xtick.labelsize": 9,
    "ytick.labelsize": 8.5,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})


def _draw_box(ax, x, y, w, h, text, fc="#FFFFFF", ec=COL_BORDER, lw=1.1, fs=8.3, ha="center", fw="normal"):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.008,rounding_size=0.012",
        facecolor=fc, edgecolor=ec, linewidth=lw, transform=ax.transAxes,
    )
    ax.add_patch(box)
    tx = x + w / 2 if ha == "center" else x + 0.018
    ax.text(tx, y + h / 2, text, ha=ha, va="center", fontsize=fs, fontweight=fw,
            color="#111111", transform=ax.transAxes, linespacing=1.28)


def _arrow(ax, x1, y1, x2, y2):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1), xycoords="axes fraction", textcoords="axes fraction",
        arrowprops=dict(arrowstyle="-|>,head_length=0.55,head_width=0.3", color=COL_BORDER, lw=1.1),
    )


def fig1_prisma() -> None:
    flow_df = pd.read_csv(TABLES / "prisma_complete_flow.csv")
    c = dict(zip(flow_df["stage"], flow_df["count"]))

    fig, ax = plt.subplots(figsize=(10.5, 7.6))
    ax.axis("off")

    # Left vertical phase ribbons
    phases = [
        (0.75, 0.21, "Identification", "#DCEAF5"),
        (0.50, 0.22, "Screening", "#E8F3EE"),
        (0.22, 0.25, "Eligibility", "#FDF1E6"),
        (0.03, 0.16, "Included", "#EFE6F2"),
    ]
    for yb, yh, label, col in phases:
        p = FancyBboxPatch((0.01, yb), 0.045, yh, boxstyle="round,pad=0.003,rounding_size=0.008",
                           facecolor=col, edgecolor=COL_BORDER, lw=0.8, transform=ax.transAxes)
        ax.add_patch(p)
        ax.text(0.0325, yb + yh / 2, label, rotation=90, ha="center", va="center",
                fontsize=9.2, fontweight="bold", color=COL_BORDER, transform=ax.transAxes)

    # Top row: Identification
    _draw_box(
        ax, 0.09, 0.76, 0.41, 0.19,
        f"Initial & expanded database searches\n"
        f"  2026-12-27: OpenAlex={c['retrieved_openalex']:,}, PubMed={c['retrieved_pubmed']}, CR=0\n"
        f"  2026-12-29 recovery: PubMed v2={c['retrieved_pubmed_v2_20261229']},\n"
        f"    Crossref={c['retrieved_crossref_recovery_20261229']} (3 HTTP 200 batches)\n"
        f"  Net new unique (recovery): n = {c['supplementary_new_unique_20261229']}",
        fc="#F2F8FC", ec=COL_HR, fs=7.8, ha="left",
    )
    _draw_box(
        ax, 0.56, 0.76, 0.41, 0.19,
        f"Other sources (backward/PMC chasing only)\n"
        f"  Reports NOT in initial/expanded DB:\n"
        f"  n = {c['reports_sought_citation_chasing']}\n"
        f"  (Casjens 2022a, Santana 2020,\n"
        f"   von Thiele Schwarz 2008 [HTTP 404])",
        fc="#FDF6EF", ec=COL_COMP, fs=7.8, ha="left",
    )

    # Screening
    _draw_box(
        ax, 0.09, 0.53, 0.41, 0.17,
        f"Initial queue triaged (n = {c['unique_records_triaged']:,})\n"
        f"  Duplicates removed: n = {c['duplicates_removed']}\n"
        f"  Manually screened (P1 + P2): n = {c['title_abstract_manually_screened']}\n"
        f"  (P1_high = {c['priority_p1_high_screened']}; P2_medium = {c['priority_p2_medium_screened']})",
        fc="#FFFFFF", ec=COL_GREEN, fs=8.0, ha="left",
    )
    _draw_box(
        ax, 0.56, 0.53, 0.41, 0.17,
        f"Excluded at title/abstract (n = {c['excluded_rule_triage_p3_p4'] + c['excluded_title_abstract_total']:,})\n"
        f"  Rule triage (P3+P4): n = {c['excluded_rule_triage_p3_p4']:,}\n"
        f"  Audit (n=100, seed=42): 0 extractable missed\n"
        f"    (95% CI [0.0%, 3.6%]); 1 paywalled 4x10\n"
        f"  Manual excluded: P1={c['excluded_title_abstract_p1']}, P2={c['excluded_title_abstract_p2']}",
        fc=COL_LIGHT, ec=COL_GRAY, fs=7.7, ha="left",
    )

    # Eligibility
    _draw_box(
        ax, 0.09, 0.25, 0.41, 0.20,
        f"Reports assessed for full-text eligibility\n"
        f"  Initial DB (P1+P2): n = {c['reports_sought_database']}\n"
        f"  Expanded DB recovery (2026-12-29): n = {c['reports_sought_database_expanded']}\n"
        f"  Citation chasing only: n = {c['reports_sought_citation_chasing']}\n"
        f"  Total full-text assessed: n = {c['reports_assessed_fulltext_total']}",
        fc="#FFFFFF", ec=COL_COMP, fs=8.0, ha="left", fw="normal",
    )
    _draw_box(
        ax, 0.56, 0.25, 0.41, 0.20,
        f"Full-text reports excluded (n = {c['excluded_fulltext_total']})\n"
        f"  Paywall / no extractable SDs: n = {c['excluded_ft_paywall_no_stats']}\n"
        f"  Full-text inaccessible / HTTP 404: n = {c['excluded_ft_inaccessible']}\n"
        f"  Overlapping cohort + paywall: n = {c['excluded_ft_overlapping_cohort']}\n"
        f"  Tables unextractable from HTML: n = {c['excluded_ft_tables_unextractable']}\n"
        f"  No comparable effect statistics: n = {c['excluded_ft_no_effect_stats']}",
        fc=COL_LIGHT, ec=COL_GRAY, fs=7.9, ha="left",
    )

    # Included
    _draw_box(
        ax, 0.09, 0.035, 0.88, 0.15,
        f"Studies included in three-level REML + CR2 meta-analysis\n"
        f"n = {c['included_reports_total']} reports ({c['included_reports_any_structured_db']} structured DB + {c['included_reports_citation_chasing']} citation-chasing only)  |  "
        f"{c['included_independent_clusters']} independent trial clusters\n"
        f"k = {c['included_effect_sizes_total']} primary-source effect sizes  "
        f"(Hour reduction: 5 clusters, k = 17  |  Compressed: 8 clusters, k = 21)",
        fc="#F6F0F8", ec=COL_PURPLE, lw=1.4, fs=7.9, fw="bold",
    )

    # Connectors
    _arrow(ax, 0.295, 0.76, 0.295, 0.70)
    _arrow(ax, 0.50, 0.615, 0.56, 0.615)
    _arrow(ax, 0.295, 0.53, 0.295, 0.45)
    # Citation chasing down into Eligibility right-side corner
    ax.plot([0.765, 0.765], [0.76, 0.725], color=COL_BORDER, lw=1.1, transform=ax.transAxes)
    ax.plot([0.765, 0.42], [0.725, 0.725], color=COL_BORDER, lw=1.1, transform=ax.transAxes)
    _arrow(ax, 0.42, 0.725, 0.42, 0.45)
    _arrow(ax, 0.50, 0.35, 0.56, 0.35)
    _arrow(ax, 0.295, 0.25, 0.295, 0.185)

    ax.set_title("Figure 1. PRISMA 2020 Flow Diagram of Literature Identification, Triage, and Inclusion",
                 fontsize=12, fontweight="bold", pad=12)
    fig.savefig(FIGS / "fig1_prisma_flow.png", dpi=300)
    plt.close(fig)


def fig2_forest_schedule_split() -> None:
    df = pd.read_csv(CODED)
    pooled = pd.read_csv(TABLES / "meta_pooled_results.csv").set_index("stratum")

    short_labels = {
        "Fan_2025_NHB": "Fan 2025",
        "Schiller_2017_SJWEH": "Schiller 2017",
        "Mullens_2024_BMC": "Mullens 2024",
        "Lee_Kawachi_2023_SHAW": "Lee & Kawachi 2023",
        "Seibt_Kreuzfeld_2023_FPH": "Seibt & Kreuzfeld 2023",
        "Amendola_2011_NIJ": "Amendola 2011",
        "Puttonen_2022_IH": "Puttonen 2022",
        "Shochat_2019_CS": "Shochat 2019",
        "Casjens_2022a_PLOS": "Casjens 2022a",
        "Casjens_2022b_PNE": "Casjens 2022b",
        "Rodriguez_Santana_2020_IJNS": "Santana 2020",
        "DallOra_2019_JONM": "Dall'Ora 2019",
        "Ooi_2021_RAD": "Ooi 2021",
        "Bernstrom_2026_HSI": "Bernstrøm 2026",
    }

    def trim(s: str, n: int = 34) -> str:
        s = str(s)
        return s if len(s) <= n else s[: n - 1] + "…"

    # Build ordered rows from top to bottom
    sections = [
        ("WELL-BEING & BURNOUT — Hour Reduction", "wellbeing_burnout", "hour_reduction", "wellbeing_burnout__hour_reduction", COL_HR),
        ("WELL-BEING & BURNOUT — Compressed", "wellbeing_burnout", "compressed", "wellbeing_burnout__compressed", COL_COMP),
        ("PRODUCTIVITY & WORK ABILITY — Hour Reduction & Compressed", "productivity", "all", "domain__productivity", COL_GRAY),
        ("JOB SATISFACTION & RETENTION — All Schedules", "job_satisfaction_retention", "all", "domain__job_satisfaction_retention", COL_PURPLE),
    ]

    rows = []
    for title, dom, sch, pkey, col in sections:
        rows.append({"kind": "header", "label": title, "color": col})
        if sch == "all":
            sub = df[df["outcome_domain"] == dom].sort_values(["schedule_type", "year", "es_id"], ascending=[False, False, True])
        else:
            sub = df[(df["outcome_domain"] == dom) & (df["schedule_type"] == sch)].sort_values(["year", "es_id"], ascending=[False, True])
        for _, r in sub.iterrows():
            src_tag = "O" if r["outcome_source"] == "objective" else "S"
            lbl = f"{short_labels.get(r['study_id'], r['study_id'])} | {trim(r['outcome_measure'])} [{src_tag}]"
            c_use = COL_HR if r["schedule_type"] == "hour_reduction" else COL_COMP
            rows.append({
                "kind": "es",
                "label": lbl,
                "g": r["hedges_g"],
                "lb": r["hedges_g"] - 1.96 * r["hedges_g_se"],
                "ub": r["hedges_g"] + 1.96 * r["hedges_g_se"],
                "se": r["hedges_g_se"],
                "color": c_use,
                "marker": "s" if r["outcome_source"] == "objective" else "o",
            })
        if pkey in pooled.index:
            pr = pooled.loc[pkey]
            ci_l = pr["ci_lb_cr2"] if np.isfinite(pr["ci_lb_cr2"]) else pr["ci_lb_reml"]
            ci_u = pr["ci_ub_cr2"] if np.isfinite(pr["ci_ub_cr2"]) else pr["ci_ub_reml"]
            tag = "CR2 CI" if np.isfinite(pr["ci_lb_cr2"]) else "REML CI"
            rows.append({
                "kind": "summary",
                "label": f"Pooled 3-level REML (n={int(pr['n_clusters'])} clusters, k={int(pr['k_effect_sizes'])}; {tag})",
                "g": pr["hedges_g"],
                "lb": ci_l,
                "ub": ci_u,
                "color": col,
            })
        rows.append({"kind": "spacer", "label": ""})

    n_rows = len(rows)
    fig, ax = plt.subplots(figsize=(13.2, max(11.0, 0.285 * n_rows + 2.1)))
    ax.axvline(0, color="#666666", linestyle="--", lw=1.0, zorder=1)

    y_positions = np.arange(n_rows)[::-1]
    for y, row in zip(y_positions, rows):
        k = row["kind"]
        if k == "header":
            ax.text(-4.15, y, row["label"], va="center", ha="left", fontsize=8.8, fontweight="bold", color=row["color"])
        elif k == "es":
            ax.plot([row["lb"], row["ub"]], [y, y], color=row["color"], lw=1.35, alpha=0.88, zorder=2)
            ms = np.clip(7.5 - 12 * row["se"], 4.2, 7.2)
            ax.plot(row["g"], y, marker=row["marker"], color=row["color"], markersize=ms,
                    markeredgecolor="white", markeredgewidth=0.4, zorder=3)
            ax.text(-4.12, y, row["label"], va="center", ha="left", fontsize=7.5, color="#222222")
            ax.text(2.75, y, f"{row['g']:+.2f} [{row['lb']:+.2f}, {row['ub']:+.2f}]",
                    va="center", ha="right", fontsize=7.4, color="#333333", family="DejaVu Sans Mono")
        elif k == "summary":
            diamond_x = [row["lb"], row["g"], row["ub"], row["g"]]
            diamond_y = [y, y + 0.34, y, y - 0.34]
            ax.fill(diamond_x, diamond_y, color=row["color"], alpha=0.92, zorder=4)
            ax.text(-4.12, y, row["label"], va="center", ha="left", fontsize=7.6, fontweight="bold", color=row["color"])
            ax.text(2.75, y, f"{row['g']:+.2f} [{row['lb']:+.2f}, {row['ub']:+.2f}]",
                    va="center", ha="right", fontsize=7.5, fontweight="bold", color=row["color"], family="DejaVu Sans Mono")

    # Legend placed cleanly below title (zero collision with x-axis)
    legend_handles = [
        plt.Line2D([0], [0], color=COL_HR, marker="o", lw=1.5, ms=6, label="Hour reduction (self-reported [S])"),
        plt.Line2D([0], [0], color=COL_HR, marker="s", lw=1.5, ms=6, label="Hour reduction (objective [O])"),
        plt.Line2D([0], [0], color=COL_COMP, marker="o", lw=1.5, ms=6, label="Compressed (self-reported [S])"),
        plt.Line2D([0], [0], color=COL_COMP, marker="s", lw=1.5, ms=6, label="Compressed (objective [O])"),
    ]
    ax.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(0.5, 1.035), ncol=4, frameon=False, fontsize=8.0)

    ax.set_xlim(-4.22, 2.82)
    ax.set_ylim(-1.0, n_rows + 0.4)
    ax.set_yticks([])
    ax.set_xticks([-1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5])
    ax.set_xlabel("Hedges' g  (positive = beneficial outcome; 95% confidence interval)", fontsize=10, fontweight="bold", labelpad=8)
    ax.spines["left"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["top"].set_visible(False)
    ax.set_title("Figure 2. Forest Plot of All 38 Effect Sizes Separated by Schedule Design and Outcome Domain",
                 fontsize=11.6, fontweight="bold", pad=28)
    fig.savefig(FIGS / "fig2_forest_schedule_split.png", dpi=300)
    plt.close(fig)


def fig3_moderator_subgroups() -> None:
    pooled = pd.read_csv(TABLES / "meta_pooled_results.csv").set_index("stratum")

    def get_row(key: str):
        r = pooled.loc[key]
        lb = r["ci_lb_cr2"] if np.isfinite(r["ci_lb_cr2"]) else r["ci_lb_reml"]
        ub = r["ci_ub_cr2"] if np.isfinite(r["ci_ub_cr2"]) else r["ci_ub_reml"]
        return r["hedges_g"], lb, ub, int(r["n_clusters"]), int(r["k_effect_sizes"]), np.isfinite(r["ci_lb_cr2"])

    panel_a = [
        ("Well-being: Hour reduction", "wellbeing_burnout__hour_reduction", COL_HR),
        ("Well-being: Compressed", "wellbeing_burnout__compressed", COL_COMP),
        ("Productivity: All schedules", "domain__productivity", COL_GRAY),
        ("Productivity: Compressed", "productivity__compressed", COL_COMP),
        ("Job satisf.: Hour reduction", "job_satisfaction_retention__hour_reduction", COL_HR),
        ("Job satisf.: Compressed", "job_satisfaction_retention__compressed", COL_COMP),
        ("All outcomes: 4×10h subset", "compressed_4x10h_subset", COL_SKY),
        ("All outcomes: 12h subset", "compressed_12h_subset", COL_COMP),
    ]
    panel_b = [
        ("All: Self-reported", "all_outcomes_combined__source_self_reported", COL_GREEN),
        ("All: Objective", "all_outcomes_combined__source_objective", COL_COMP),
        ("Well-being: Self-reported", "wellbeing_burnout__source_self_reported", COL_GREEN),
        ("Well-being: Objective", "wellbeing_burnout__source_objective", COL_COMP),
        ("All: Opt-in selection", "subgroup__selection_type_opt_in", COL_HR),
        ("All: Mandatory policy", "subgroup__selection_type_policy_mandatory", COL_GRAY),
        ("All: Follow-up ≤ 6 mo", "subgroup__followup_band_0_to_6m", COL_PURPLE),
        ("All: Follow-up > 6 mo", "subgroup__followup_band_over_6m", COL_PURPLE),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(12.6, 5.4), sharex=True)
    for ax, items, title in [
        (axes[0], panel_a, "A. Schedule Design × Outcome Domain"),
        (axes[1], panel_b, "B. Measurement Source, Selection & Follow-Up"),
    ]:
        ax.axvline(0, color="#666666", linestyle="--", lw=1.0, zorder=1)
        ys = np.arange(len(items))[::-1]
        for y, (lbl, key, col) in zip(ys, items):
            if key not in pooled.index:
                continue
            g, lb, ub, nc, kk, is_cr2 = get_row(key)
            lb_clip = max(lb, -1.55)
            ub_clip = min(ub, 1.85)
            ax.plot([lb_clip, ub_clip], [y, y], color=col, lw=2.1, zorder=2)
            ax.plot(g, y, marker="D", color=col, ms=7.2, markeredgecolor="white", markeredgewidth=0.6, zorder=3)
            tag = "CR2" if is_cr2 else "REML"
            ax.text(1.90, y, f"{g:+.2f} (n={nc}, k={kk})", va="center", ha="left", fontsize=7.6, color="#333333")
            if lb < -1.55:
                ax.annotate("", xy=(-1.60, y), xytext=(-1.48, y), arrowprops=dict(arrowstyle="->", color=col, lw=1.4))
            if ub > 1.85:
                ax.annotate("", xy=(1.89, y), xytext=(1.77, y), arrowprops=dict(arrowstyle="->", color=col, lw=1.4))
        ax.set_yticks(ys)
        ax.set_yticklabels([x[0] for x in items], fontsize=8.5)
        ax.set_xlim(-1.62, 1.90)
        ax.set_xticks([-1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5])
        ax.set_xlabel("Pooled Hedges' g (95% CR2 or REML CI)", fontsize=9.5, fontweight="bold")
        ax.set_title(title, fontsize=10.5, fontweight="bold", pad=8)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="x", linestyle=":", alpha=0.45, color="#AAAAAA")

    fig.suptitle("Figure 3. Stratified Subgroup Estimates Across Schedule Types, Measurement Sources, and Study Design",
                 fontsize=12, fontweight="bold", y=1.02)
    plt.subplots_adjust(wspace=0.78)
    fig.savefig(FIGS / "fig3_moderator_subgroups.png", dpi=300)
    plt.close(fig)


def fig4_oecd_eurostat_metareg() -> None:
    df = pd.read_csv(CODED)
    macro = pd.read_csv(TABLES / "macro_panel_merge_summary.csv")
    mods = pd.read_csv(TABLES / "meta_moderator_tests.csv")

    merged = df.merge(
        macro[["study_id", "data_collection_year", "hours_cut_weekly", "oecd_baseline_annual_hours", "eurostat_baseline_weekly_hours"]].drop_duplicates(),
        on=["study_id", "data_collection_year", "hours_cut_weekly"],
        how="left",
    )

    def _wls_line(x, y, v):
        w = 1.0 / np.clip(v, 1e-4, None)
        X = np.column_stack([np.ones_like(x), x])
        XtWX_inv = np.linalg.inv(X.T @ (w[:, None] * X))
        beta = XtWX_inv @ (X.T @ (w * y))
        xg = np.linspace(x.min() - (x.max() - x.min()) * 0.05, x.max() + (x.max() - x.min()) * 0.05, 100)
        Xg = np.column_stack([np.ones_like(xg), xg])
        yg = Xg @ beta
        resid = y - X @ beta
        s2 = np.sum(w * resid**2) / max(len(y) - 2, 1)
        se = np.sqrt(np.einsum("ij,jk,ik->i", Xg, XtWX_inv * s2, Xg))
        return xg, yg, yg - 1.96 * se, yg + 1.96 * se

    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.2), sharey=True)

    # Panel A: OECD Annual Hours
    ax = axes[0]
    sub_o = merged.dropna(subset=["oecd_baseline_annual_hours"]).copy()
    ax.axhline(0, color="#666666", linestyle="--", lw=0.9, zorder=1)
    xg, yg, lo, hi = _wls_line(sub_o["oecd_baseline_annual_hours"].to_numpy(), sub_o["hedges_g"].to_numpy(), sub_o["hedges_g_var"].to_numpy())
    ax.fill_between(xg, lo, hi, color="#CCCCCC", alpha=0.35, zorder=1)
    ax.plot(xg, yg, color=COL_GRAY, lw=1.6, zorder=2)

    for sch, col, lbl in [("hour_reduction", COL_HR, "Hour reduction"), ("compressed", COL_COMP, "Compressed")]:
        s = sub_o[sub_o["schedule_type"] == sch]
        sizes = np.clip(6.0 / np.sqrt(s["hedges_g_var"]), 28, 360)
        ax.scatter(s["oecd_baseline_annual_hours"], s["hedges_g"], s=sizes, c=col, alpha=0.72,
                   edgecolors="white", linewidth=0.7, label=lbl, zorder=3)

    # Minimal clean country labels at cluster means
    cm = sub_o.groupby("iso3_country_code").agg(x=("oecd_baseline_annual_hours", "mean"), y=("hedges_g", "mean")).reset_index()
    for _, r in cm.iterrows():
        dy = 0.14 if r["iso3_country_code"] not in {"DEU", "GBR"} else -0.22
        ax.text(r["x"], r["y"] + dy, r["iso3_country_code"], fontsize=7.5, ha="center", color="#222222", fontweight="bold")

    m_row = mods[(mods["outcome_domain"] == "all_outcomes_combined") & (mods["moderator"] == "oecd_baseline_annual_hours")].iloc[0]
    ax.text(0.03, 0.96,
            f"3-level slope: {m_row['slope_or_diff']:+.4f} / h\n"
            f"REML p = {m_row['p_reml']:.3f} | CR2 p = {m_row['p_cr2']:.3f}\n"
            f"n = {int(m_row['n_clusters'])} clusters, k = {int(m_row['k_used'])}",
            transform=ax.transAxes, va="top", ha="left", fontsize=8.0,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#BBBBBB", alpha=0.9))
    ax.set_xlabel("OECD Average Annual Hours Actually Worked (lag 0 yr)", fontsize=9.8, fontweight="bold")
    ax.set_ylabel("Hedges' g (positive = improvement)", fontsize=10, fontweight="bold")
    ax.set_title("A. Cross-Level Pattern vs. OECD Annual Hours", fontsize=10.5, fontweight="bold", pad=8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(linestyle=":", alpha=0.4)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CCCCCC", fontsize=8.3)

    # Panel B: Eurostat Weekly Hours (lfsa_ewhun2)
    ax = axes[1]
    sub_e = merged.dropna(subset=["eurostat_baseline_weekly_hours"]).copy()
    ax.axhline(0, color="#666666", linestyle="--", lw=0.9, zorder=1)
    xg2, yg2, lo2, hi2 = _wls_line(sub_e["eurostat_baseline_weekly_hours"].to_numpy(), sub_e["hedges_g"].to_numpy(), sub_e["hedges_g_var"].to_numpy())
    ax.fill_between(xg2, lo2, hi2, color="#CCCCCC", alpha=0.35, zorder=1)
    ax.plot(xg2, yg2, color=COL_GRAY, lw=1.6, zorder=2)

    for sch, col, lbl in [("hour_reduction", COL_HR, "Hour reduction"), ("compressed", COL_COMP, "Compressed")]:
        s = sub_e[sub_e["schedule_type"] == sch]
        sizes = np.clip(6.0 / np.sqrt(s["hedges_g_var"]), 28, 360)
        ax.scatter(s["eurostat_baseline_weekly_hours"], s["hedges_g"], s=sizes, c=col, alpha=0.72,
                   edgecolors="white", linewidth=0.7, label=lbl, zorder=3)

    cm2 = sub_e.groupby("iso3_country_code").agg(x=("eurostat_baseline_weekly_hours", "mean"), y=("hedges_g", "mean")).reset_index()
    for _, r in cm2.iterrows():
        dy = 0.14 if r["iso3_country_code"] not in {"DEU", "GBR"} else -0.22
        ax.text(r["x"], r["y"] + dy, r["iso3_country_code"], fontsize=7.5, ha="center", color="#222222", fontweight="bold")

    m_row2 = mods[(mods["outcome_domain"] == "all_outcomes_combined") & (mods["moderator"] == "eurostat_baseline_weekly_hours")].iloc[0]
    ax.text(0.03, 0.96,
            f"3-level slope: {m_row2['slope_or_diff']:+.3f} / h\n"
            f"REML p = {m_row2['p_reml']:.3f} | CR2 p = {m_row2['p_cr2']:.3f}\n"
            f"n = {int(m_row2['n_clusters'])} clusters, k = {int(m_row2['k_used'])}",
            transform=ax.transAxes, va="top", ha="left", fontsize=8.0,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#BBBBBB", alpha=0.9))
    ax.set_xlabel("Eurostat Full-Time Usual Weekly Hours (lfsa_ewhun2)", fontsize=9.8, fontweight="bold")
    ax.set_title("B. Cross-Level Pattern vs. Eurostat Weekly Hours", fontsize=10.5, fontweight="bold", pad=8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(linestyle=":", alpha=0.4)

    ax.set_ylim(-1.65, 1.55)
    fig.suptitle("Figure 4. Bubble Meta-Regression Against Macro Baseline Working-Hours Panels (bubble size ∝ 1/SE)",
                 fontsize=11.6, fontweight="bold", y=1.02)
    plt.subplots_adjust(wspace=0.08)
    fig.savefig(FIGS / "fig4_oecd_eurostat_metareg.png", dpi=300)
    plt.close(fig)


def fig5_funnel_and_loo() -> None:
    df = pd.read_csv(CODED)
    bias = pd.read_csv(TABLES / "meta_publication_bias.csv").set_index("outcome_domain")
    loo = pd.read_csv(TABLES / "meta_leave_one_out.csv")
    pooled = pd.read_csv(TABLES / "meta_pooled_results.csv").set_index("stratum")

    fig, axes = plt.subplots(1, 2, figsize=(12.6, 5.4))

    # Panel A: Contour-enhanced funnel plot (all outcomes)
    ax = axes[0]
    se_max = 0.28
    se_grid = np.linspace(0, se_max, 200)
    # Contours centered at null (0)
    ax.fill_betweenx(se_grid, -2.576 * se_grid, 2.576 * se_grid, color="#EAECEE", alpha=0.85, label="0.01 < p ≤ 0.05")
    ax.fill_betweenx(se_grid, -1.960 * se_grid, 1.960 * se_grid, color="#D5D8DC", alpha=0.90, label="0.05 < p ≤ 0.10")
    ax.fill_betweenx(se_grid, -1.645 * se_grid, 1.645 * se_grid, color="#FFFFFF", alpha=0.98, label="p > 0.10")
    ax.axvline(0, color="#555555", linestyle="--", lw=1.0, zorder=2)

    g_all = pooled.loc["domain__all_outcomes_combined", "hedges_g"]
    ax.axvline(g_all, color=COL_PURPLE, linestyle=":", lw=1.4, zorder=2, label=f"Pooled g = {g_all:+.2f}")

    for sch, col, lbl in [("hour_reduction", COL_HR, "Hour reduction"), ("compressed", COL_COMP, "Compressed")]:
        s = df[df["schedule_type"] == sch]
        ax.scatter(s["hedges_g"], s["hedges_g_se"], c=col, s=38, alpha=0.85, edgecolors="white", linewidth=0.5, label=lbl, zorder=4)

    br = bias.loc["all_outcomes_combined"]
    ax.text(0.03, 0.04,
            f"Multilevel Egger slope = {br['egger_slope']:+.2f} (CR2 p = {br['egger_p_cr2']:.3f})\n"
            f"PET intercept = {br['pet_intercept']:+.2f} (CR2 p = {br['pet_p_cr2']:.3f})\n"
            f"PEESE intercept = {br['peese_intercept']:+.2f} (CR2 p = {br['peese_p_cr2']:.3f})",
            transform=ax.transAxes, va="bottom", ha="left", fontsize=7.6,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#BBBBBB", alpha=0.92))

    ax.set_ylim(se_max, 0)
    ax.set_xlim(-1.55, 1.55)
    ax.set_xlabel("Hedges' g (positive = improvement)", fontsize=9.8, fontweight="bold")
    ax.set_ylabel("Standard Error of Hedges' g", fontsize=9.8, fontweight="bold")
    ax.set_title("A. Contour-Enhanced Funnel Plot (All k = 38 Effects)", fontsize=10.5, fontweight="bold", pad=8)
    ax.legend(loc="upper left", fontsize=7.1, frameon=True, facecolor="white", edgecolor="#CCCCCC")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel B: Leave-one-cluster-out (Well-being & Burnout + Productivity)
    ax = axes[1]
    l_wb = loo[loo["stratum"] == "wellbeing_burnout"].sort_values("hedges_g")
    l_pr = loo[loo["stratum"] == "productivity"].sort_values("hedges_g")

    items = []
    for _, r in l_wb.iterrows():
        items.append((f"WB omit {r['omitted_cluster_id']}", r["hedges_g"], r["ci_lb_reml"], r["ci_ub_reml"], COL_HR))
    items.append(("", np.nan, np.nan, np.nan, None))
    for _, r in l_pr.iterrows():
        items.append((f"PR omit {r['omitted_cluster_id']}", r["hedges_g"], r["ci_lb_reml"], r["ci_ub_reml"], COL_COMP))

    ys = np.arange(len(items))[::-1]
    ax.axvline(0, color="#555555", linestyle="--", lw=1.0, zorder=1)
    ax.axvline(pooled.loc["domain__wellbeing_burnout", "hedges_g"], color=COL_HR, linestyle=":", lw=1.2, alpha=0.75, label="Full WB pooled g")
    ax.axvline(pooled.loc["domain__productivity", "hedges_g"], color=COL_COMP, linestyle=":", lw=1.2, alpha=0.75, label="Full PR pooled g")

    for y, (lbl, g, lb, ub, col) in zip(ys, items):
        if col is None:
            continue
        ax.plot([lb, ub], [y, y], color=col, lw=1.6, zorder=2)
        ax.plot(g, y, marker="o", color=col, ms=5.5, markeredgecolor="white", markeredgewidth=0.4, zorder=3)

    ax.set_yticks([y for y, it in zip(ys, items) if it[4] is not None])
    ax.set_yticklabels([it[0] for it in items if it[4] is not None], fontsize=7.6)
    ax.set_xlim(-0.55, 0.85)
    ax.set_xlabel("Pooled Hedges' g (95% REML CI)", fontsize=9.8, fontweight="bold")
    ax.set_title("B. Leave-One-Cluster-Out Sensitivity (WB & PR)", fontsize=10.5, fontweight="bold", pad=8)
    ax.legend(loc="lower right", fontsize=7.6, frameon=True, facecolor="white", edgecolor="#CCCCCC")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", linestyle=":", alpha=0.4)

    fig.suptitle("Figure 5. Publication Bias Diagnostics and Leave-One-Cluster-Out Sensitivity",
                 fontsize=12, fontweight="bold", y=1.02)
    plt.subplots_adjust(wspace=0.44)
    fig.savefig(FIGS / "fig5_funnel_and_loo.png", dpi=300)
    plt.close(fig)


def fig6_risk_of_bias() -> None:
    rob = pd.read_csv(TABLES / "risk_of_bias_table.csv")

    short_labels = {
        "Fan_2025_NHB": "Fan 2025 [HR]",
        "Schiller_2017_SJWEH": "Schiller 2017 [HR]",
        "Mullens_2024_BMC": "Mullens 2024 [HR]",
        "Lee_Kawachi_2023_SHAW": "Lee & Kawachi 2023 [HR]",
        "Seibt_Kreuzfeld_2023_FPH": "Seibt & Kreuzfeld 2023 [HR]",
        "Amendola_2011_NIJ": "Amendola 2011 [CWW]",
        "Puttonen_2022_IH": "Puttonen 2022 [CWW]",
        "Shochat_2019_CS": "Shochat 2019 [CWW]",
        "Casjens_2022a_PLOS": "Casjens 2022a [CWW]",
        "Casjens_2022b_PNE": "Casjens 2022b [CWW]",
        "Rodriguez_Santana_2020_IJNS": "Santana 2020 [CWW]",
        "DallOra_2019_JONM": "Dall'Ora 2019 [CWW]",
        "Ooi_2021_RAD": "Ooi 2021 [CWW]",
        "Bernstrom_2026_HSI": "Bernstrøm 2026 [CWW]",
    }

    # Colorblind-safe Okabe-Ito inspired mapping
    rating_style = {
        "Low": ("#009E73", "L"),
        "Some concerns": ("#E69F00", "SC"),
        "Moderate": ("#E69F00", "M"),
        "Serious": ("#D55E00", "S"),
        "High": ("#D55E00", "H"),
        "Critical": ("#882255", "C"),
    }

    rob2 = rob[rob["rob_tool"] == "RoB 2"].reset_index(drop=True)
    ri = rob[rob["rob_tool"] == "ROBINS-I"].reset_index(drop=True)

    fig = plt.figure(figsize=(13.6, 8.4))
    gs = fig.add_gridspec(
        2, 2,
        height_ratios=[1.2, 4.35],
        width_ratios=[1.38, 1.0],
        hspace=0.52,
        wspace=0.56,
        top=0.81,
        bottom=0.125,
        left=0.17,
        right=0.97,
    )

    # Top-left: RoB 2 Traffic Light (2 RCTs)
    ax_r2 = fig.add_subplot(gs[0, 0])
    d_cols_r2 = ["d1", "d2", "d3", "d4", "d5", "overall_rob"]
    d_lbls_r2 = ["D1\nRand.", "D2\nDev.", "D3\nMiss.", "D4\nMeas.", "D5\nSel.", "Overall"]
    ax_r2.set_xlim(-0.5, len(d_cols_r2) - 0.5)
    ax_r2.set_ylim(-0.5, len(rob2) - 0.5)
    ax_r2.set_aspect("equal", adjustable="box")
    for r_idx, row in rob2.iterrows():
        y = len(rob2) - 1 - r_idx
        for c_idx, col in enumerate(d_cols_r2):
            val = str(row[col])
            color, sym = rating_style.get(val, ("#CCCCCC", "?"))
            circ = plt.Circle((c_idx, y), 0.36, color=color, ec="white", lw=0.8)
            ax_r2.add_patch(circ)
            ax_r2.text(c_idx, y, sym, ha="center", va="center", color="white", fontsize=7.5, fontweight="bold")
    ax_r2.set_yticks(np.arange(len(rob2))[::-1])
    ax_r2.set_yticklabels([short_labels.get(s, s) for s in rob2["study_id"]], fontsize=8.4)
    ax_r2.set_xticks(np.arange(len(d_cols_r2)))
    ax_r2.set_xticklabels(d_lbls_r2, fontsize=7.6)
    ax_r2.xaxis.tick_top()
    ax_r2.set_title("A1. RoB 2 Appraisal (Randomized Trials, n = 2)", fontsize=9.8, fontweight="bold", pad=28)
    for sp in ax_r2.spines.values():
        sp.set_visible(False)
    ax_r2.tick_params(length=0)

    # Bottom-left: ROBINS-I Traffic Light (12 non-randomized studies)
    ax_ri = fig.add_subplot(gs[1, 0])
    d_cols_ri = ["d1", "d2", "d3", "d4", "d5", "d6", "d7", "overall_rob"]
    d_lbls_ri = ["D1\nConf.", "D2\nSel.", "D3\nCls.", "D4\nDev.", "D5\nMiss.", "D6\nMeas.", "D7\nRep.", "Over-\nall"]
    ax_ri.set_xlim(-0.5, len(d_cols_ri) - 0.5)
    ax_ri.set_ylim(-0.5, len(ri) - 0.5)
    ax_ri.set_aspect("equal", adjustable="box")
    for r_idx, row in ri.iterrows():
        y = len(ri) - 1 - r_idx
        for c_idx, col in enumerate(d_cols_ri):
            val = str(row[col])
            color, sym = rating_style.get(val, ("#CCCCCC", "?"))
            circ = plt.Circle((c_idx, y), 0.37, color=color, ec="white", lw=0.7)
            ax_ri.add_patch(circ)
            ax_ri.text(c_idx, y, sym, ha="center", va="center", color="white", fontsize=7.1, fontweight="bold")
    ax_ri.set_yticks(np.arange(len(ri))[::-1])
    ax_ri.set_yticklabels([short_labels.get(s, s) for s in ri["study_id"]], fontsize=8.2)
    ax_ri.set_xticks(np.arange(len(d_cols_ri)))
    ax_ri.set_xticklabels(d_lbls_ri, fontsize=7.3)
    ax_ri.xaxis.tick_top()
    ax_ri.set_title("A2. ROBINS-I Appraisal (Non-Randomized Studies, n = 12)", fontsize=9.8, fontweight="bold", pad=28)
    for sp in ax_ri.spines.values():
        sp.set_visible(False)
    ax_ri.tick_params(length=0)

    # Right column (spanning both rows): Stacked domain summary for ROBINS-I + Overall all 14
    ax_sum = fig.add_subplot(gs[:, 1])
    cats = ["Low", "Moderate / SC", "Serious / High", "Critical"]
    cat_cols = ["#009E73", "#E69F00", "#D55E00", "#882255"]

    def _bucket(val: str) -> str:
        if val == "Low":
            return "Low"
        if val in {"Moderate", "Some concerns"}:
            return "Moderate / SC"
        if val in {"Serious", "High"}:
            return "Serious / High"
        return "Critical"

    bar_defs = [
        ("ROBINS-I D1: Confounding", ri["d1"]),
        ("ROBINS-I D2: Selection", ri["d2"]),
        ("ROBINS-I D3: Classification", ri["d3"]),
        ("ROBINS-I D4: Deviations", ri["d4"]),
        ("ROBINS-I D5: Missing data", ri["d5"]),
        ("ROBINS-I D6: Measurement", ri["d6"]),
        ("ROBINS-I D7: Reporting", ri["d7"]),
        ("ROBINS-I Overall (n=12)", ri["overall_rob"]),
        ("All 14 Studies Overall", rob["overall_rob"]),
    ]
    ys = np.arange(len(bar_defs))[::-1]
    for y, (_, series) in zip(ys, bar_defs):
        counts = series.map(_bucket).value_counts()
        tot = len(series)
        left = 0.0
        for cat, col in zip(cats, cat_cols):
            pct = 100.0 * counts.get(cat, 0) / tot
            if pct > 0:
                ax_sum.barh(y, pct, left=left, height=0.62, color=col, edgecolor="white", lw=0.7)
                if pct >= 12:
                    ax_sum.text(left + pct / 2, y, f"{pct:.0f}%", ha="center", va="center",
                                color="white", fontsize=7.2, fontweight="bold")
                left += pct

    ax_sum.set_yticks(ys)
    ax_sum.set_yticklabels([b[0] for b in bar_defs], fontsize=8.2)
    ax_sum.set_xlim(0, 100)
    ax_sum.set_xlabel("Share of Assessed Studies (%)", fontsize=9.5, fontweight="bold")
    ax_sum.set_title("B. Domain & Overall Risk Distribution", fontsize=10.2, fontweight="bold", pad=16)
    ax_sum.spines["top"].set_visible(False)
    ax_sum.spines["right"].set_visible(False)

    legend_patches = [
        patches.Patch(color="#009E73", label="Low (L)"),
        patches.Patch(color="#E69F00", label="Moderate / Some concerns (M / SC)"),
        patches.Patch(color="#D55E00", label="Serious / High (S / H)"),
        patches.Patch(color="#882255", label="Critical (C)"),
    ]
    fig.legend(handles=legend_patches, loc="lower center", bbox_to_anchor=(0.52, 0.015), ncol=4, frameon=False, fontsize=8.4)
    fig.suptitle("Figure 6. Risk of Bias Assessment (Cochrane RoB 2 and ROBINS-I) Across All 14 Included Reports",
                 fontsize=12.0, fontweight="bold", y=0.955)
    fig.savefig(FIGS / "fig6_risk_of_bias.png", dpi=300)
    plt.close(fig)


def main() -> None:
    FIGS.mkdir(parents=True, exist_ok=True)
    for old in list(FIGS.glob("forest_*.png")) + list(FIGS.glob("funnel_*.png")):
        old.unlink()
    fig1_prisma()
    fig2_forest_schedule_split()
    fig3_moderator_subgroups()
    fig4_oecd_eurostat_metareg()
    fig5_funnel_and_loo()
    fig6_risk_of_bias()
    for p in sorted(FIGS.glob("fig*.png")):
        print(f"  Generated {p.relative_to(REPO_ROOT)} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
