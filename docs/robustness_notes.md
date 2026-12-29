# Robustness, Provenance, and Methodological Notes

**Frozen Snapshot Dates:** `2026-12-27` (initial retrieval & macro panels) + `2026-12-29` (supplementary database recovery, P3/P4 false-negative audit, and RoB 2/ROBINS-I appraisal)

**Primary Target Journal:** *Management Review Quarterly* (Springer, Hybrid OA, $0 subscription track)

## 1. Search Snapshots, Recovery, and PRISMA 2020 Reconciliation
- Initial database retrieval executed on `2026-12-27` via `src/03_full_search_and_dedup.py`:
  - OpenAlex API: `1,231` records
  - PubMed E-utilities: `60` records
  - Crossref API: `0` records (HTTP 429 rate limiting during batch query; isolated per source so OpenAlex and PubMed completed cleanly)
  - Deduplication removed `53` duplicate entries, yielding `1,238` unique records triaged into `P1_high` (`40`), `P2_medium` (`116`), `P3_check` (`314`), and `P4_low` (`768`).
- Supplementary database recovery executed on `2026-12-29` via `src/03f_supplementary_db_search.py` (raw JSONs stored in gitignored `data/raw/`):
  - Expanded PubMed v2 query (WTR + compressed/10h/12h shift terms): `310` retrieved (`63` overlapping, `247` net new unique).
  - Crossref `query.title` recovery (3 focused batches, all 3 returning HTTP 200 with exponential backoff): `600` raw retrieved (`593` unique within Crossref, `133` overlapping prior sets, `460` net new unique).
  - Total supplementary recovery: `910` raw / `707` net new unique records (`2,201` total raw / `1,945` total unique across both snapshots).
  - Structured DB capture of included reports jumped from `4/14` (28.6%) to **`12/14` (85.7%)**: PubMed v2 alone captured `10/14`, Crossref captured `6/14` (including `Amendola_2011_NIJ`). Only **`2/14`** remained citation-chasing only (`Casjens_2022a_PLOS` companion cohort, `Rodriguez_Santana_2020_IJNS`).
- Full reconciliation is stored in `audited_outputs/tables/prisma_complete_flow.csv` (`33` rows), `audited_outputs/tables/fulltext_screening_log.csv` (`24` full-text assessed → `14` included reports across `13` independent `trial_cluster_id`s, `38` effect sizes), `audited_outputs/tables/supplementary_db_recovery_summary.csv`, and `audited_outputs/tables/included_capture_source_matrix.csv`.

## 2. Stratified Random P3/P4 False-Negative Audit (`src/03g_audit_p3_p4_sample.py`)
- Sample: `n = 100` (`50` `P3_check` + `50` `P4_low`), fixed random seed `42`, stored in `config/p3_p4_audit_sample.yaml` and exported to `audited_outputs/tables/p3_p4_false_negative_audit.csv` and `p3_p4_audit_summary.csv`.
- `P3_check` (`n = 50`): `0` openly extractable missed (`0.0%`, 95% Clopper–Pearson CI `[0.0%, 7.11%]`); `1` borderline paywalled candidate (`REC_01143`, Facer & Wadsworth 2008, `10.1177/0734371x08315138`, post-only municipal 4×10h research note; `2.0%` any-candidate rate, 95% CI `[0.05%, 10.65%]`).
- `P4_low` (`n = 50`): `0` missed (`0.0%`, 95% CI `[0.0%, 7.11%]`).
- `Combined_P3_P4` (`n = 100`): **`0` openly extractable missed (`0.0%`, 95% CI `[0.0%, 3.62%]`)**, `1` borderline paywalled (`1.0%` any-candidate rate, 95% CI `[0.03%, 5.45%]`).

## 3. Risk of Bias Appraisal (`src/03h_export_rob_table.py`)
- Assessments recorded in `config/risk_of_bias_assessments.yaml` and exported to `audited_outputs/tables/risk_of_bias_table.csv` (`14` rows) and `risk_of_bias_summary.csv`:
  - **Cochrane RoB 2** (`n = 2` randomized trials): `2` `Some concerns` (`Schiller_2017_SJWEH`, `Amendola_2011_NIJ`) → `Low_or_Moderate`.
  - **ROBINS-I** (`n = 12` non-randomized studies): `6` `Moderate`, `5` `Serious`, `1` `Critical` (`Seibt_Kreuzfeld_2023_FPH`).
  - Harmonized tiers: `Low_or_Moderate` = `8` reports (`7` clusters, `k = 22`; `7` compressed + `1` hour-reduction) vs. `Serious_or_Critical` = `6` reports (`6` clusters, `k = 16`).
- Single-rater appraisal caveat noted explicitly in Limitations.

## 4. Primary-Source Corrections Caught During Verification
- **`PMC10024172` (`10.1016/j.shaw.2022.11.001`)**: Verified authors are Hye-Eun Lee and Ichiro Kawachi (2023). Note that pay maintenance was coded `"yes"` conservatively based on statutory hours reform context; sensitivity checks excluding pay/non-controlled studies confirm robustness.
- **`PMC13487131` (`10.1177/11786329261471203`)**: Verified authors are Bernstrøm, Ingelsrud, Indregard, and Seglem (2026), evaluating 1,031 Norwegian long-term care institutions (320 treated, 711 control).
- **`Amendola_2011_NIJ`**: Companion peer-reviewed journal article verified on OpenAlex and Crossref as `10.1007/s11292-011-9135-7` (*Journal of Experimental Criminology*, 7(4), 407–442). Exact ANCOVA adjusted means and MSE tables were transcribed from the official NIJ Grant 2005-FS-BX-0057 report (`NCJ 237330`).
- **`Rodriguez_Santana_2020_IJNS` (`10.1016/j.ijnurstu.2020.103611`)**: Author list corrected to match OpenAlex/Crossref: Rodriguez Santana, Anaya-Montes, Chalkley, Jacobs, and Kowalski (2020).

## 5. Macro Working-Hours Panel Merge Specification
- **OECD SDMX (`OECD.ELS.SAE,DSD_HW@DF_AVG_ANN_HRS_WKD`)**: 2,308 rows, 46 ISO3 economies, 2000–2025, retrieved `2026-12-27`. Exact lag-0 match for 12 of 13 independent clusters (Singapore 2020 absent from OECD).
- **Eurostat (`lfsa_ewhun2`, DOI `10.2908/lfsa_ewhun2`)**: 58,861 raw rows, 32 ISO3 economies, 2008–2025, retrieved `2026-12-27`. Filtered strictly to `nace_r2 == "TOTAL"`, `wstatus == "EMP"`, `worktime == "FT"`, `age == "Y15-64"`, `sex == "T"` (660 canonical rows). Read as `colClasses = "character"` in R to prevent `"T"` from coercing to logical `TRUE`. Exact lag-0 match for 6 of 7 European clusters (Sweden 2006 precedes 2008 panel start).
- Exact matched values and lags per cluster are exported to `audited_outputs/tables/macro_panel_merge_summary.csv`.

## 6. Key Sensitivity & RoB-Stratified Findings (`meta_pooled_results.csv`, `meta_sensitivity_checks.csv`)
- **Pre–post correlation *r* (`0.30` / `0.50` / `0.70`)**: Virtually invariant (well-being hour-reduction *g* = `+0.3558` / `+0.3557` / `+0.3555`).
- **Risk-of-bias stratification**:
  - Well-being `Low_or_Moderate` (6 papers, 5 clusters, `k = 14`): *g* = `−0.067` (95% REML CI `[−0.506, +0.372]`, CR2 SE = `0.206`, *p* = `0.762`, *I*² = `97.1%`).
  - Well-being `Serious_or_Critical` (4 papers, 4 clusters, `k = 11`): *g* = `+0.334` (95% REML CI `[+0.117, +0.550]`, *p* = `0.006`; CR2 *p* = `0.063`, *I*² = `92.5%`).
  - `rob_tier` moderator (`Serious_or_Critical` vs `Low_or_Moderate`): well-being Δ*g* = `+0.405` (REML *p* = `0.124`, CR2 *p* = `0.132`, pseudo-*R*² = `10.02%`); productivity Δ*g* = `+0.112` (CR2 *p* = `0.809`); all outcomes Δ*g* = `+0.229` (CR2 *p* = `0.240`).
- **Leave-one-cluster-out (`meta_leave_one_out.csv`)**:
  - Omitting `DEU_IND_2018` (`Casjens 2022a/b`) lifts overall well-being from `+0.116` to `+0.220` (REML *p* = `0.034`, CR2 *p* = `0.061`).
  - Omitting `KOR_MFG_2010` (`Lee & Kawachi 2023`) lifts hour-reduction well-being from `+0.356` to `+0.413` (CR2 *p* = `0.024`).
  - Omitting `USA_POLICE_2008` (`ES22` overtime reduction) drops pooled productivity from `+0.167` to `+0.028` (CR2 *p* = `0.835`).
- **Controlled longitudinal designs only**: Well-being *g* = `+0.100` (CR2 *p* = `0.587`), productivity *g* = `+0.211` (CR2 *p* = `0.379`).
- **Cluster-mean 2-level aggregation**: Well-being *g* = `+0.116`, productivity *g* = `+0.170`, all outcomes *g* = `+0.073`.
- **Mandatory policies only (well-being)**: *g* = `+0.007` (CR2 *p* = `0.967`), contrasting with opt-in pilots (*g* = `+0.498`).
