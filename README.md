# four-day-workweek-meta

**Does Pay-Preserving Work-Time Reduction Improve Well-Being Without Sacrificing Output? A Multilevel Meta-Analysis Separating Hour Reduction from Compressed Schedules, Integrated with OECD and Eurostat Hours-Worked Panels**

「週4日勤務（給与維持型）」は本当に生産性と健康を両立するのか？―総労働時間削減 vs. 圧縮勤務の分岐を検証する多層メタ分析と国際労働統計パネルの統合解析

* **Origin Archive**: [`netch-git/paper-idea-archive`](https://github.com/netch-git/paper-idea-archive) (`006`)
* **Base Constitution**: [`netch-git/paper-template`](https://github.com/netch-git/paper-template)

---

## Overview

This repository houses a reproducible, zero-survey / zero-experiment research pipeline combining:
1. **Outcome-Separated Three-Level Meta-Analysis** (`metafor` + `clubSandwich` CR2 RVE): Synthesizing intervention and comparative studies (2000–2026) separating *pay-preserving total hour reduction* (30–35h/week) from *compressed schedules* (4×10h), and splitting outcomes into (a) well-being & burnout, (b) job satisfaction & turnover intention, and (c) productivity (self-reported vs. objective metrics).
2. **Cross-Level Working-Hours Panel Integration**: Merging primary study country × year keys with **OECD Average annual hours actually worked per worker** (`OECD.ELS.SAE,DSD_HW@DF_AVG_ANN_HRS_WKD`) and **Eurostat `lfsa_ewhun2`** (average usual weekly hours worked in the main job, DOI: [`10.2908/lfsa_ewhun2`](https://doi.org/10.2908/lfsa_ewhun2)).

## Target Journals (Subscription Hybrid / Zero-APC Track)

1. **Human Resource Management Journal / New Technology, Work and Employment** (Wiley / Hybrid OA, $0 subscription track)
2. **Work, Employment and Society** (SAGE / Hybrid OA, $0 subscription track)
3. **Management Review Quarterly** (Springer / Hybrid OA, $0 subscription track)

## Open Data Sources

* **OECD Average annual hours actually worked per worker**: `OECD.ELS.SAE,DSD_HW@DF_AVG_ANN_HRS_WKD` (SDMX REST API / [OECD Data Explorer](https://data-explorer.oecd.org/))
* **Eurostat (`lfsa_ewhun2`)**: DOI [`10.2908/lfsa_ewhun2`](https://doi.org/10.2908/lfsa_ewhun2) (annual usual weekly hours worked, 2008–2026)
* **OpenAlex API / Semantic Scholar / PubMed / Crossref / J-STAGE / arXiv / SocArXiv** (zero-cost bibliographic retrieval)

## Repository Layout

```text
four-day-workweek-meta/
├── GEMINI.md                  # Research & reproducibility constitution
├── CITATION.cff               # Software & citation metadata
├── config/
│   ├── search_config.yaml     # Externalized PRISMA query, PICOS & open-data config
│   └── p1_screening_decisions.yaml  # Audited P1_high (40 records) title/abstract decisions
├── protocol/
│   └── proposal.md            # Full research proposal & OSF pre-registration draft
├── notebooks/
│   ├── 00_colab_setup_and_pilot.ipynb        # Drive mount, git clone/sync & pilot run
│   ├── 01_full_search_and_screening.ipynb    # Full search (OpenAlex/PubMed/Crossref) & dedup
│   └── 02_screening_export_and_meta.ipynb    # Screening prioritization, P1_high sync & R 3-level meta-analysis
├── src/                       # Numbered reproducible pipeline scripts (01_*, 02_*, 03c_screen_p1_high.py, ...)
├── scripts/                   # Helper & audit scripts (audit_manuscript.py)
├── audited_outputs/
│   ├── figures/               # Publication-ready 300 DPI figures
│   └── tables/                # Audited CSV summary tables
├── manuscript/
│   ├── _quarto.yml
│   └── manuscript.qmd         # Single-source manuscript (docx / pdf / tex)
└── tests/
    ├── test_smoke.py          # Repository & compliance smoke tests
    └── test_pipeline_utils.py # Script, template, notebook & audit unit tests
```

## Google Colab Execution (Recommended)

Open [`notebooks/00_colab_setup_and_pilot.ipynb`](notebooks/00_colab_setup_and_pilot.ipynb) in Google Colab. It mounts Google Drive, clones/syncs this repository to `/content/drive/MyDrive/research/four-day-workweek-meta` (`git clone` / `git pull --rebase`), installs `requirements.txt`, loads `OPENALEX_API_KEY` from Colab Secrets, runs unit tests, and executes the macro-data fetch (`src/01_fetch_macro_hours.py`) and OpenAlex pilot retrieval (`src/02_openalex_pilot.py`).

## Setup & Verification

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m unittest discover -s tests -v
python3 scripts/audit_manuscript.py --manuscript manuscript/manuscript.qmd
```
