#!/usr/bin/env python3
"""03e_build_prisma_logs.py

Reconcile initial 2026-12-27 database search counts, 2026-12-29 supplementary
PubMed v2 + Crossref recovery counts, P1/P2 manual title-abstract screening,
P3/P4 stratified false-negative audit, backward/repository citation chasing,
and final included studies into:
  - audited_outputs/tables/fulltext_screening_log.csv
  - audited_outputs/tables/prisma_complete_flow.csv
"""

from __future__ import annotations

import csv
import pathlib
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_TABLES = REPO_ROOT / "audited_outputs" / "tables"

FULLTEXT_RECORDS = [
    # --- Initial database search (2026-12-27): P1_high includes (8) ---
    ("REC_00254", "database_initial", "10.1038/s41562-025-02259-6", "Fan et al. (2025), Nature Human Behaviour", "include", "", "Fan_2025_NHB", "hour_reduction", "Initial DB + PubMed v2 + Crossref; NSF PAR 10636509 Table 2A/B (7 effect sizes)"),
    ("REC_00407", "database_initial", "10.1186/s12889-024-19161-x", "Mullens & Laurijssen (2024), BMC Public Health", "include", "", "Mullens_2024_BMC", "hour_reduction", "Initial DB + PubMed v2; PMC11212234 Results & Table 3 (1 effect size)"),
    ("REC_00410", "database_initial", "10.71086/iajobhrm/v11i2/iajobhrm1105", "Four-Day Workweek Trials and Productivity Outcomes in Knowledge-Intensive Firms (2024)", "exclude", "fulltext_inaccessible", "", "", "Full-text PDF and verifiable primary statistical tables inaccessible"),
    ("REC_00231", "database_initial", "10.71086/iajobhrm/v12i3/iajobhrm1247", "Exploring Four-Day Workweek Arrangements and Their Implications (2025)", "exclude", "fulltext_inaccessible", "", "", "Full-text PDF and verifiable primary statistical tables inaccessible"),
    ("REC_00812", "database_initial", "10.1080/13691457.2019.1656171", "Barck-Holst et al. (2019), European Journal of Social Work", "exclude", "paywall_no_extractable_stats", "", "", "Publisher paywall; pre/post group SDs not openly extractable"),
    ("REC_00948", "database_initial", "10.1177/0020872815580045", "Barck-Holst et al. (2015), International Social Work", "exclude", "paywall_overlapping_cohort", "", "", "Publisher paywall; overlapping Swedish social services cohort"),
    ("REC_00274", "database_initial", "10.3390/su17114904", "Deconstructing Sustainability Challenges in the Transition to a Four-Day Workweek (2025)", "exclude", "no_comparable_effect_stats", "", "", "Mixed-methods case study lacking comparable pre-post effect sizes"),
    ("REC_00589", "database_initial", "10.1080/19012276.2022.2138516", "Lindfors & von Thiele Schwarz (2022), Nordic Psychology", "exclude", "tables_not_extractable", "", "", "Numeric summary tables not embedded in accessible HTML text"),
    # --- Initial database search (2026-12-27): P2_medium includes (5) ---
    ("REC_00584", "database_initial", "10.1016/j.shaw.2022.11.001", "Lee & Kawachi (2023), Safety and Health at Work", "include", "", "Lee_Kawachi_2023_SHAW", "hour_reduction", "Initial DB + Crossref; PMC10024172 Table 5 (2 effect sizes, 6-9m and 18-24m)"),
    ("REC_01234", "database_initial", "10.3389/fpubh.2023.1293239", "Seibt & Kreuzfeld (2023), Frontiers in Public Health", "include", "", "Seibt_Kreuzfeld_2023_FPH", "hour_reduction", "Initial DB + PubMed v2; PMC10710235 Table 3 (2 effect sizes; pay not maintained, cross-sectional)"),
    ("REC_01180", "database_initial", "10.1080/13668800500049704", "Anttila et al. (2005), Community, Work & Family", "exclude", "paywall_no_extractable_stats", "", "", "Publisher paywall; full-text statistical tables inaccessible"),
    ("REC_00400", "database_initial", "10.1080/1359432x.2024.2379061", "Mühl & Korunka (2024), Eur J Work Organ Psychol", "exclude", "paywall_no_extractable_stats", "", "", "Publisher paywall; latent change score SDs not openly extractable"),
    ("REC_01181", "database_initial", "10.7202/051171ar", "The Impact of Compressed Workweek on Absenteeism: Ontario Prison Guards (2005)", "exclude", "paywall_no_extractable_stats", "", "", "Full-text statistical tables not openly extractable"),
    # --- Expanded structured DB recovery (2026-12-29: PubMed v2 + Crossref) — 8 reports ---
    ("REC_EXP_001", "database_expanded_recovery", "10.5271/sjweh.3610", "Schiller et al. (2017), SJWEH", "include", "", "Schiller_2017_SJWEH", "hour_reduction", "Captured by expanded PubMed v2; open-access SJWEH Table 4 (5 effect sizes, cluster RCT)"),
    ("REC_EXP_002", "database_expanded_recovery", "10.1007/s11292-011-9135-7", "Amendola et al. (2011), J Exp Criminol / NIJ 237330", "include", "", "Amendola_2011_NIJ", "compressed", "Captured by Crossref recovery; NIJ Grant 237330 ANCOVA tables (5 effect sizes, RCT)"),
    ("REC_EXP_003", "database_expanded_recovery", "10.2486/indhealth.2021-0052", "Puttonen et al. (2022), Industrial Health", "include", "", "Puttonen_2022_IH", "compressed", "Captured by expanded PubMed v2; PMC8980689 Tables 2-3 (5 effect sizes)"),
    ("REC_EXP_004", "database_expanded_recovery", "10.3390/clockssleep1020020", "Shochat et al. (2019), Clocks & Sleep", "include", "", "Shochat_2019_CS", "compressed", "Captured by expanded PubMed v2 + Crossref; PMC7445838 Tables 1-2 (3 effect sizes)"),
    ("REC_EXP_005", "database_expanded_recovery", "10.1016/j.psyneuen.2022.105858", "Casjens et al. (2022b), Psychoneuroendocrinology", "include", "", "Casjens_2022b_PNE", "compressed", "Captured by expanded PubMed v2; PMC9251898 Table 1 (1 effect size, hair cortisol; DEU_IND_2018)"),
    ("REC_EXP_006", "database_expanded_recovery", "10.1111/jonm.12643", "Dall'Ora et al. (2019), J Nurs Manag", "include", "", "DallOra_2019_JONM", "compressed", "Captured by expanded PubMed v2; PMC7328726 Table 2 (2 effect sizes, sickness absence OR)"),
    ("REC_EXP_007", "database_expanded_recovery", "10.1016/j.radi.2020.11.007", "Ooi et al. (2021), Radiography", "include", "", "Ooi_2021_RAD", "compressed", "Captured by expanded PubMed v2 + Crossref; PMC7685134 Table 4 (1 effect size, image reject counts)"),
    ("REC_EXP_008", "database_expanded_recovery", "10.1177/11786329261471203", "Bernstrøm et al. (2026), Health Services Insights", "include", "", "Bernstrom_2026_HSI", "compressed", "Captured by expanded PubMed v2 + Crossref; PMC13487131 Tables 2-3 (1 effect size, adverse diagnoses DiD)"),
    # --- Backward / PMC repository citation chasing only (3 reports) ---
    ("CHASE_001", "citation_chasing", "10.1371/journal.pone.0262049", "Casjens et al. (2022a), PLoS ONE", "include", "", "Casjens_2022a_PLOS", "compressed", "Companion cohort report linked from Casjens 2022b; PMC8740972 Table 3 (2 effect sizes, actigraphy; DEU_IND_2018)"),
    ("CHASE_002", "citation_chasing", "10.1016/j.ijnurstu.2020.103611", "Rodriguez Santana et al. (2020), Int J Nurs Stud", "include", "", "Rodriguez_Santana_2020_IJNS", "compressed", "Citation-chased via nursing shift reviews; PMC7700891 Tables 1-2 (1 effect size, sickness absence DiD)"),
    ("CHASE_003", "citation_chasing", "10.5271/sjweh.1227", "von Thiele Schwarz et al. (2008), SJWEH", "exclude", "fulltext_inaccessible", "", "", "Download endpoint returned HTTP 404 HTML; excluded from coding"),
]


def main() -> None:
    OUT_TABLES.mkdir(parents=True, exist_ok=True)

    prisma_raw = {}
    with (OUT_TABLES / "prisma_flow_counts.csv").open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            prisma_raw[row["prisma_stage"]] = int(row["count"])

    priority_counts = {}
    with (OUT_TABLES / "screening_priority_summary.csv").open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            priority_counts[row["priority_tier"]] = int(row["count"])

    supp_map = {}
    supp_path = OUT_TABLES / "supplementary_db_recovery_summary.csv"
    if supp_path.is_file():
        with supp_path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                supp_map[row["metric"]] = int(row["count"])

    p1 = yaml.safe_load((REPO_ROOT / "config/p1_screening_decisions.yaml").read_text(encoding="utf-8"))["decisions"]
    p2 = yaml.safe_load((REPO_ROOT / "config/p2_screening_decisions.yaml").read_text(encoding="utf-8"))["decisions"]

    p1_inc = sum(1 for v in p1.values() if v["screen_decision"] == "include")
    p1_exc = sum(1 for v in p1.values() if v["screen_decision"] == "exclude")
    p2_inc = sum(1 for v in p2.values() if v["screen_decision"] == "include")
    p2_exc = sum(1 for v in p2.values() if v["screen_decision"] == "exclude")

    with (OUT_TABLES / "included_studies_table.csv").open(encoding="utf-8", newline="") as fh:
        inc_rows = list(csv.DictReader(fh))
    n_papers = len(inc_rows)
    n_clusters = len({r["trial_cluster_id"] for r in inc_rows})
    with (OUT_TABLES / "effect_sizes_audited.csv").open(encoding="utf-8", newline="") as fh:
        n_es = sum(1 for _ in csv.DictReader(fh))

    ft_path = OUT_TABLES / "fulltext_screening_log.csv"
    with ft_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([
            "record_id", "retrieval_source", "doi", "citation_label",
            "fulltext_decision", "exclude_reason", "study_id", "schedule_type", "notes"
        ])
        w.writerows(FULLTEXT_RECORDS)

    db_init_ft = [r for r in FULLTEXT_RECORDS if r[1] == "database_initial"]
    db_exp_ft = [r for r in FULLTEXT_RECORDS if r[1] == "database_expanded_recovery"]
    chase_ft = [r for r in FULLTEXT_RECORDS if r[1] == "citation_chasing"]
    ft_inc = [r for r in FULLTEXT_RECORDS if r[4] == "include"]
    ft_exc = [r for r in FULLTEXT_RECORDS if r[4] == "exclude"]

    assert len(db_init_ft) == p1_inc + p2_inc, f"Initial DB full-text mismatch: {len(db_init_ft)} vs {p1_inc + p2_inc}"
    assert len(ft_inc) == n_papers, f"Included papers mismatch: {len(ft_inc)} vs {n_papers}"
    if supp_map:
        assert len(db_exp_ft) == supp_map["included_captured_any_structured_db"] - supp_map["included_captured_initial_db"]

    excl_reasons = {}
    for r in ft_exc:
        excl_reasons[r[5]] = excl_reasons.get(r[5], 0) + 1

    flow_rows = [
        ("identification", "retrieved_openalex", prisma_raw["retrieved_openalex"], "Initial 2026-12-27 OpenAlex API query"),
        ("identification", "retrieved_pubmed", prisma_raw["retrieved_pubmed"], "Initial 2026-12-27 PubMed E-utilities query"),
        ("identification", "retrieved_crossref", prisma_raw["retrieved_crossref"], "Initial 2026-12-27 HTTP 429 rate-limited"),
        ("identification", "retrieved_total", prisma_raw["retrieved_total"], "Initial 2026-12-27 total database records"),
        ("identification", "duplicates_removed", prisma_raw["duplicates_removed"], "Initial DOI and normalized title deduplication"),
        ("identification", "retrieved_pubmed_v2_20261229", supp_map.get("pubmed_v2_retrieved", 0), "Expanded WTR + 10h/12h shift PubMed query (2026-12-29)"),
        ("identification", "retrieved_crossref_recovery_20261229", supp_map.get("crossref_raw_retrieved", 0), "3 focused Crossref title batches HTTP 200 (2026-12-29)"),
        ("identification", "supplementary_new_unique_20261229", supp_map.get("supplementary_total_new_unique", 0), "Net new unique records from PubMed v2 + Crossref recovery"),
        ("screening", "unique_records_triaged", prisma_raw["unique_records_to_screen"], "Initial queue P1+P2+P3+P4"),
        ("screening", "priority_p1_high_screened", priority_counts["P1_high"], "Manual title/abstract review"),
        ("screening", "priority_p2_medium_screened", priority_counts["P2_medium"], "Manual title/abstract review"),
        ("screening", "title_abstract_manually_screened", len(p1) + len(p2), "P1_high + P2_medium"),
        ("screening", "excluded_rule_triage_p3_p4", priority_counts["P3_check"] + priority_counts["P4_low"], "Rule triage (validated via n=100 random audit)"),
        ("screening", "excluded_title_abstract_p1", p1_exc, "Manual P1_high exclusion"),
        ("screening", "excluded_title_abstract_p2", p2_exc, "Manual P2_medium exclusion"),
        ("screening", "excluded_title_abstract_total", p1_exc + p2_exc, "P1 + P2 exclusions"),
        ("eligibility", "reports_sought_database", len(db_init_ft), "Initial DB P1 (8) + P2 (5) includes"),
        ("eligibility", "reports_sought_database_expanded", len(db_exp_ft), "Recovered by PubMed v2 + Crossref (2026-12-29)"),
        ("eligibility", "reports_sought_citation_chasing", len(chase_ft), "Citation chasing only (not in initial/expanded DB)"),
        ("eligibility", "reports_assessed_fulltext_total", len(FULLTEXT_RECORDS), "Initial DB + expanded DB + citation chasing"),
        ("eligibility", "excluded_fulltext_total", len(ft_exc), "See reason breakdown below"),
        ("eligibility", "excluded_ft_paywall_no_stats", excl_reasons.get("paywall_no_extractable_stats", 0), "Paywall / unextractable group SDs"),
        ("eligibility", "excluded_ft_inaccessible", excl_reasons.get("fulltext_inaccessible", 0), "Unreachable PDF / HTTP 404"),
        ("eligibility", "excluded_ft_overlapping_cohort", excl_reasons.get("paywall_overlapping_cohort", 0), "Overlapping cohort + paywall"),
        ("eligibility", "excluded_ft_tables_unextractable", excl_reasons.get("tables_not_extractable", 0), "Tables absent from accessible HTML"),
        ("eligibility", "excluded_ft_no_effect_stats", excl_reasons.get("no_comparable_effect_stats", 0), "Qualitative / non-comparable design"),
        ("included", "included_reports_total", n_papers, "12 structured DB + 2 citation-chasing only"),
        ("included", "included_reports_database", sum(1 for r in db_init_ft if r[4] == "include"), "Initial 2026-12-27 DB search"),
        ("included", "included_reports_database_expanded", sum(1 for r in db_exp_ft if r[4] == "include"), "Expanded PubMed v2 + Crossref recovery (2026-12-29)"),
        ("included", "included_reports_any_structured_db", sum(1 for r in db_init_ft + db_exp_ft if r[4] == "include"), "Union of initial + expanded structured DB queries"),
        ("included", "included_reports_citation_chasing", sum(1 for r in chase_ft if r[4] == "include"), "Casjens 2022a (cohort companion) & Santana 2020"),
        ("included", "included_independent_clusters", n_clusters, "Casjens 2022a & 2022b share DEU_IND_2018"),
        ("included", "included_effect_sizes_total", n_es, "ES01-ES38 verified against primary sources"),
    ]

    pc_path = OUT_TABLES / "prisma_complete_flow.csv"
    with pc_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["prisma_phase", "stage", "count", "notes"])
        w.writerows(flow_rows)

    print(f"[DONE] Wrote {ft_path} ({len(FULLTEXT_RECORDS)} rows) and {pc_path} ({len(flow_rows)} rows).")
    print(f"       Reconciled: {n_papers} papers (12 structured DB + 2 chasing-only) | {n_clusters} clusters | {n_es} effect sizes.")


if __name__ == "__main__":
    main()
