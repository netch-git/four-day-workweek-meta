# Robustness, Provenance, and Methodological Notes

**Frozen Snapshot Date:** `2026-12-27`

## 1. Search Snapshot and Crossref HTTP 429 Note
- Database retrieval executed on `2026-12-27` via `src/03_full_search_and_dedup.py`:
  - OpenAlex API: `1,231` records
  - PubMed E-utilities: `60` records
  - Crossref API: `0` records (HTTP 429 rate limiting during batch query; isolated per source so OpenAlex and PubMed completed cleanly)
- Deduplication removed `53` duplicate entries, yielding `1,238` unique records triaged into `P1_high` (`40`), `P2_medium` (`116`), `P3_check` (`314`), and `P4_low` (`768`).
- Structured backward/repository citation chasing added `11` full-text reports (10 included, 1 excluded due to HTTP 404 HTML endpoint).
- Full reconciliation is stored in `audited_outputs/tables/prisma_complete_flow.csv` and `audited_outputs/tables/fulltext_screening_log.csv` (`24` full-text assessed → `14` included reports across `13` independent `trial_cluster_id`s, `38` effect sizes).

## 2. Primary-Source Corrections Caught During Verification
- **`PMC10024172` (`10.1016/j.shaw.2022.11.001`)**: Verified authors are Hye-Eun Lee and Ichiro Kawachi (2023). Note that pay maintenance was coded `"yes"` conservatively based on statutory hours reform context; sensitivity checks excluding pay/non-controlled studies confirm robustness.
- **`PMC13487131` (`10.1177/11786329261471203`)**: Verified authors are Bernstrøm, Ingelsrud, Indregard, and Seglem (2026), evaluating 1,031 Norwegian long-term care institutions (320 treated, 711 control).
- **`Amendola_2011_NIJ`**: Companion peer-reviewed journal article verified on OpenAlex and Crossref as `10.1007/s11292-011-9135-7` (*Journal of Experimental Criminology*, 7(4), 407–442). Exact ANCOVA adjusted means and MSE tables were transcribed from the official NIJ Grant 2005-FS-BX-0057 report (`NCJ 237330`).
- **`Rodriguez_Santana_2020_IJNS` (`10.1016/j.ijnurstu.2020.103611`)**: Author list corrected to match OpenAlex/Crossref: Rodriguez Santana, Anaya-Montes, Chalkley, Jacobs, and Kowalski (2020).

## 3. Macro Working-Hours Panel Merge Specification
- **OECD SDMX (`OECD.ELS.SAE,DSD_HW@DF_AVG_ANN_HRS_WKD`)**: 2,308 rows, 46 ISO3 economies, 2000–2025, retrieved `2026-12-27`. Exact lag-0 match for 12 of 13 independent clusters (Singapore 2020 absent from OECD).
- **Eurostat (`lfsa_ewhun2`, DOI `10.2908/lfsa_ewhun2`)**: 58,861 raw rows, 32 ISO3 economies, 2008–2025, retrieved `2026-12-27`. Filtered strictly to `nace_r2 == "TOTAL"`, `wstatus == "EMP"`, `worktime == "FT"`, `age == "Y15-64"`, `sex == "T"` (660 canonical rows). Read as `colClasses = "character"` in R to prevent `"T"` from coercing to logical `TRUE`. Exact lag-0 match for 6 of 7 European clusters (Sweden 2006 precedes 2008 panel start).
- Exact matched values and lags per cluster are exported to `audited_outputs/tables/macro_panel_merge_summary.csv`.

## 4. Key Sensitivity Findings (`meta_sensitivity_checks.csv`)
- **Pre–post correlation *r* (`0.30` / `0.50` / `0.70`)**: Virtually invariant (well-being hour-reduction *g* = `+0.3558` / `+0.3557` / `+0.3555`).
- **Leave-one-cluster-out (`meta_leave_one_out.csv`)**:
  - Omitting `DEU_IND_2018` (`Casjens 2022a/b`) lifts overall well-being from `+0.116` to `+0.220` (REML *p* = `0.034`, CR2 *p* = `0.061`).
  - Omitting `KOR_MFG_2010` (`Lee & Kawachi 2023`) lifts hour-reduction well-being from `+0.356` to `+0.413` (CR2 *p* = `0.024`).
  - Omitting `USA_POLICE_2008` (`ES22` overtime reduction) drops pooled productivity from `+0.167` to `+0.028` (CR2 *p* = `0.835`).
- **Controlled longitudinal designs only**: Well-being *g* = `+0.100` (CR2 *p* = `0.587`), productivity *g* = `+0.211` (CR2 *p* = `0.379`).
- **Cluster-mean 2-level aggregation**: Well-being *g* = `+0.116`, productivity *g* = `+0.170`, all outcomes *g* = `+0.073`.
- **Mandatory policies only (well-being)**: *g* = `+0.007` (CR2 *p* = `0.967`), contrasting with opt-in pilots (*g* = `+0.498`).
