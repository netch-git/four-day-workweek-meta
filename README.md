# four-day-workweek-meta

**Divergent Well-Being and Productivity Effects of Pay-Preserving Work-Time Reduction and Compressed Workweeks**

「週4日勤務（給与維持型）」は本当に生産性と健康を両立するのか？―総労働時間削減 vs. 圧縮勤務の分岐を検証する多層メタ分析と国際労働統計パネルの統合解析

* **Origin Archive**: [`netch-git/paper-idea-archive`](https://github.com/netch-git/paper-idea-archive) (`006`)
* **Writing & Self-Audit Policy**: Ported from [`netch-git/ai-rhetoric-vs-substance`](https://github.com/netch-git/ai-rhetoric-vs-substance) (`config/lexicons.yaml` + `scripts/audit_manuscript.py` v3)
* **Frozen Snapshot Date**: `2026-12-27`

---

## Audited Summary (`2026-12-27` Snapshot)

* **Literature screening (PRISMA 2020)**: `1,291` database records (OpenAlex `1,231`, PubMed `60`, Crossref `0` due to HTTP 429) → `53` duplicates removed → `1,238` unique records triaged (`P1_high=40`, `P2_medium=116` manually screened; `1,082` `P3+P4` rule-triaged) + `11` citation-chased PMC/NIJ/SJWEH reports → `24` full-text assessed → **`14` included primary reports** (`13` independent `trial_cluster_id`s, **`38` primary-source effect sizes** `ES01`–`ES38`).
* **Macro panels (lag-0 matches)**: OECD `DF_AVG_ANN_HRS_WKD` (`2,308` rows, 46 ISO3, `12/13` clusters matched) and Eurostat `lfsa_ewhun2` (`10.2908/lfsa_ewhun2`, `58,861` raw / `660` filtered canonical rows, `6/7` European clusters matched).
* **Core findings** (`metafor 5.2.1` + `clubSandwich 0.7.1` CR2, seed `42`):
  * Well-being & burnout (**hour reduction**, 4 clusters, *k*=13): *g* = **+0.356** (95% REML CI `[+0.125, +0.586]`, *p* = `0.006`; CR2 *p* = `0.051`).
  * Well-being & burnout (**compressed**, 5 clusters, *k*=12): *g* = **−0.126** (95% REML CI `[−0.565, +0.312]`, *p* = `0.539`; CR2 *p* = `0.567`). Schedule contrast Δ*g* = **+0.483** (REML *p* = `0.038`, CR2 *p* = `0.060`, pseudo-*R*² = `25.0%`).
  * Measurement source (**all outcomes**, *k*=38): self-reported *g* = **+0.349** (CR2 *p* = `0.015`) vs. objective *g* = **−0.077** (CR2 *p* = `0.624`); contrast Δ*g* = **+0.464** (CR2 *p* = `0.037`, pseudo-*R*² = `34.2%`).
  * Objective productivity in pay-preserving hour-reduction trials: **0 studies** (evidence gap).
* **Bibliography verification**: `33` entries in `manuscript/references.bib` (`31/31` DOIs verified live via Crossref/DataCite; `2` official non-DOI primary sources logged in `audited_outputs/tables/doi_verification_log.csv`).

## Repository Layout

```text
four-day-workweek-meta/
├── GEMINI.md                  # Research & reproducibility constitution
├── CITATION.cff               # Software & citation metadata
├── config/
│   ├── search_config.yaml               # PRISMA query, PICOS & open-data config
│   ├── p1_screening_decisions.yaml      # Audited P1_high (40) title/abstract decisions
│   ├── p2_screening_decisions.yaml      # Audited P2_medium (116) title/abstract decisions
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
│   ├── 04_meta_analysis.R               # 3-level REML + CR2 meta-analysis & macro merge
│   └── 05_plot_publication_figures.py   # Five 300 DPI Okabe–Ito figures
├── scripts/
│   ├── verify_and_build_bib.py          # API DOI verifier & BibTeX builder
│   ├── audit_manuscript.py              # Strict v3 manuscript & cover-letter auditor
│   └── apply_submission_metadata.py     # Double-anonymous vs. preprint metadata switcher
├── audited_outputs/
│   ├── figures/                         # fig1–fig5 (300 DPI PNG)
│   └── tables/                          # Audited CSV outputs (git-tracked)
├── manuscript/
│   ├── manuscript.qmd                   # Single-source master manuscript (anonymous)
│   ├── cover_letter.md                  # Double-anonymous cover letter
│   ├── references.bib                   # 100% API-verified BibTeX bibliography
│   ├── manuscript_submission.docx       # Rendered anonymous submission Word file
│   ├── manuscript_submission.tex        # Rendered anonymous LaTeX file
│   └── manuscript_preprint.pdf          # Rendered named preprint PDF
└── tests/                               # Unit & compliance tests
```

## Full Reproduction Commands

```bash
python3 src/03d_build_coded_dataset.py
python3 src/03e_build_prisma_logs.py
Rscript src/04_meta_analysis.R
python3 src/05_plot_publication_figures.py
python3 scripts/verify_and_build_bib.py
python3 scripts/audit_manuscript.py --manuscript manuscript/manuscript.qmd --bib manuscript/references.bib --cover-letter manuscript/cover_letter.md
python3 -m unittest discover -s tests -v
```
