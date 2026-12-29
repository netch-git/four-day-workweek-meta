# four-day-workweek-meta

**Divergent Well-Being and Productivity Effects of Pay-Preserving Work-Time Reduction and Compressed Workweeks**

「週4日勤務（給与維持型）」は本当に生産性と健康を両立するのか？―総労働時間削減 vs. 圧縮勤務の分岐を検証する多層メタ分析と国際労働統計パネルの統合解析

* **Origin Archive**: [`netch-git/paper-idea-archive`](https://github.com/netch-git/paper-idea-archive) (`006`)
* **Writing & Self-Audit Policy**: Ported from [`netch-git/ai-rhetoric-vs-substance`](https://github.com/netch-git/ai-rhetoric-vs-substance) (`config/lexicons.yaml` + `scripts/audit_manuscript.py` v3)
* **Primary Target Journal**: *Management Review Quarterly* (Springer, Hybrid OA, $0 subscription track)
* **Frozen Snapshot Dates**: `2026-12-27` (initial) + `2026-12-29` (supplementary DB recovery, P3/P4 audit, RoB 2/ROBINS-I)

---

## Audited Summary (`2026-12-27` + `2026-12-29` Snapshots)

* **Literature screening & recovery (PRISMA 2020)**: Initial `1,291` database records (`1,231` OpenAlex, `60` PubMed, `0` Crossref [HTTP 429]; `1,238` unique after `53` duplicates removed) + `2026-12-29` supplementary DB recovery (`310` PubMed v2 [`247` net new], `600` raw / `593` unique Crossref across 3/3 HTTP 200 batches [`460` net new]; `707` net new unique → **`1,945` total unique**). Full-text assessment (`24` reports) yielded **`14` included primary reports** (`12/14` captured by structured databases; `2/14` citation-chasing only) across **`13` independent `trial_cluster_id`s** and **`38` primary-source effect sizes** (`ES01`–`ES38`).
* **P3/P4 false-negative audit (`n = 100`, `seed = 42`)**: `0/100` openly extractable eligible trials missed (`0.0%`, 95% Clopper–Pearson CI `[0.0%, 3.62%]`); `1/50` `P3_check` paywalled post-only 4×10h research note flagged (`REC_01143`).
* **Risk of bias appraisal (RoB 2 & ROBINS-I)**: `2` RCTs (`Some concerns` on RoB 2); `12` non-randomized studies (`6` `Moderate`, `5` `Serious`, `1` `Critical` on ROBINS-I). Harmonized tiers: `Low_or_Moderate` = `8` reports (`7` clusters, `k = 22`) vs. `Serious_or_Critical` = `6` reports (`6` clusters, `k = 16`).
* **Macro panels (lag-0 matches)**: OECD `DF_AVG_ANN_HRS_WKD` (`2,308` rows, 46 ISO3, `12/13` clusters matched) and Eurostat `lfsa_ewhun2` (`10.2908/lfsa_ewhun2`, `58,861` raw / `660` filtered canonical rows, `6/7` European clusters matched).
* **Core findings** (`metafor 5.2.1` + `clubSandwich 0.7.1` CR2, seed `42`):
  * Well-being & burnout (**hour reduction**, 4 clusters, *k*=13): *g* = **+0.356** (95% REML CI `[+0.125, +0.586]`, *p* = `0.006`; CR2 *p* = `0.051`).
  * Well-being & burnout (**compressed**, 5 clusters, *k*=12): *g* = **−0.126** (95% REML CI `[−0.565, +0.312]`, *p* = `0.539`; CR2 *p* = `0.567`). Schedule contrast Δ*g* = **+0.483** (REML *p* = `0.038`, CR2 *p* = `0.060`, pseudo-*R*² = `25.0%`).
  * Measurement source (**all outcomes**, *k*=38): self-reported *g* = **+0.349** (CR2 *p* = `0.015`) vs. objective *g* = **−0.077** (CR2 *p* = `0.624`); contrast Δ*g* = **+0.464** (CR2 *p* = `0.037`, pseudo-*R*² = `34.2%`).
  * Risk-of-bias stratification (**well-being**): `Low_or_Moderate` *g* = **−0.067** (CR2 *p* = `0.762`) vs. `Serious_or_Critical` *g* = **+0.334** (REML *p* = `0.006`, CR2 *p* = `0.063`; contrast Δ*g* = `+0.405`, CR2 *p* = `0.132`).
  * Objective productivity in pay-preserving hour-reduction trials: **0 studies** (evidence gap).
* **Bibliography verification**: `35` entries in `manuscript/references.bib` (`33/33` DOIs verified live via Crossref/DataCite; `2` official non-DOI primary sources logged in `audited_outputs/tables/doi_verification_log.csv`).

## Repository Layout

```text
four-day-workweek-meta/
├── GEMINI.md                  # Research & reproducibility constitution
├── CITATION.cff               # Software & citation metadata
├── config/
│   ├── search_config.yaml               # PRISMA query, PICOS & open-data config
│   ├── p1_screening_decisions.yaml      # Audited P1_high (40) title/abstract decisions
│   ├── p2_screening_decisions.yaml      # Audited P2_medium (116) title/abstract decisions
│   ├── p3_p4_audit_sample.yaml          # Stratified random P3/P4 audit (n=100, seed=42)
│   ├── risk_of_bias_assessments.yaml    # RoB 2 (n=2) & ROBINS-I (n=12) appraisals
│   ├── extracted_primary_stats.yaml     # Verbatim primary-source stats (ES01–ES38)
│   └── lexicons.yaml                    # ai-rhetoric-vs-substance v3 audit rules
├── docs/
│   └── robustness_notes.md              # Provenance, corrections & sensitivity notes
├── notebooks/                           # Google Colab Drive-synced notebooks (00–02)
├── src/
│   ├── 01_fetch_macro_hours.py          # OECD & Eurostat lfsa_ewhun2 fetcher
│   ├── 02_openalex_pilot.py             # OpenAlex pilot retrieval
│   ├── 03_full_search_and_dedup.py      # Full search & deduplication
│   ├── 03b_prioritize_screening.py      # Rule-based priority triage (P1–P4)
│   ├── 03c_screen_p1_high.py            # P1_high decision application & log export
│   ├── 03d_build_coded_dataset.py       # Deterministic Hedges' g builder (ES01–ES38)
│   ├── 03e_build_prisma_logs.py         # PRISMA 2020 reconciliation logs
│   ├── 03f_supplementary_db_search.py   # PubMed v2 & Crossref HTTP 200 recovery
│   ├── 03g_audit_p3_p4_sample.py        # P3/P4 false-negative audit & Clopper-Pearson CIs
│   ├── 03h_export_rob_table.py          # RoB 2 & ROBINS-I table/summary exporter
│   ├── 04_meta_analysis.R               # 3-level REML + CR2 meta-analysis, RoB & macro merge
│   └── 05_plot_publication_figures.py   # Six 300 DPI Okabe–Ito figures (fig1–fig6)
├── scripts/
│   ├── verify_and_build_bib.py          # API DOI verifier & BibTeX builder
│   ├── audit_manuscript.py              # Strict v3 manuscript & cover-letter auditor
│   └── apply_submission_metadata.py     # Double-anonymous vs. preprint metadata switcher
├── audited_outputs/
│   ├── figures/                         # fig1–fig6 (300 DPI PNG)
│   └── tables/                          # Audited CSV outputs (git-tracked)
├── manuscript/
│   ├── manuscript.qmd                   # Single-source master manuscript (anonymous)
│   ├── cover_letter.md                  # Double-anonymous MRQ cover letter
│   ├── references.bib                   # 100% API-verified BibTeX bibliography (35 entries)
│   ├── manuscript_submission.docx       # Rendered anonymous submission Word file
│   ├── manuscript_submission.tex        # Rendered anonymous LaTeX file
│   └── manuscript_preprint.pdf          # Rendered named preprint PDF
└── tests/                               # Unit & compliance tests
```

## Full Reproduction Commands

```bash
python3 src/03d_build_coded_dataset.py
python3 src/03f_supplementary_db_search.py
python3 src/03e_build_prisma_logs.py
python3 src/03g_audit_p3_p4_sample.py
python3 src/03h_export_rob_table.py
Rscript src/04_meta_analysis.R
python3 src/05_plot_publication_figures.py
python3 scripts/verify_and_build_bib.py
python3 scripts/audit_manuscript.py --manuscript manuscript/manuscript.qmd --bib manuscript/references.bib --cover-letter manuscript/cover_letter.md
python3 -m unittest discover -s tests -v
```
