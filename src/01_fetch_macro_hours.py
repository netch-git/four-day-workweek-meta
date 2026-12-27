#!/usr/bin/env python3
"""Fetch OECD and Eurostat working-hours panel datasets.

Outputs:
  - Raw snapshots (gitignored): data/raw/oecd_annual_hours_<date>.csv
                                data/raw/eurostat_lfsa_ewhun2_<date>.csv
  - Processed panels (gitignored): data/processed/oecd_annual_hours_clean.csv
                                   data/processed/eurostat_lfsa_ewhun2_clean.csv
  - Audited manifest (tracked): audited_outputs/tables/macro_data_manifest.csv

Usage:
  python3 src/01_fetch_macro_hours.py --config config/search_config.yaml
  python3 src/01_fetch_macro_hours.py --config config/search_config.yaml --dry-run
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import pathlib
import sys
from typing import Any

import pandas as pd
import requests
import yaml


OECD_SDMX_URL = (
    "https://sdmx.oecd.org/public/rest/data/"
    "OECD.ELS.SAE,DSD_HW@DF_AVG_ANN_HRS_WKD/all"
    "?startPeriod=2000&endPeriod=2026&format=csvfilewithlabels"
)

EUROSTAT_SDMX_URL = (
    "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/lfsa_ewhun2/"
    "A..EMP+SAL.FT+TOTAL.Y15-64.T.HR."
    "?format=SDMX-CSV&startPeriod=2008"
)

# Common Eurostat ISO-2 (including EL/UK exceptions) to ISO-3 mapping.
EUROSTAT_GEO_TO_ISO3: dict[str, str] = {
    "AT": "AUT",
    "BE": "BEL",
    "BG": "BGR",
    "CH": "CHE",
    "CY": "CYP",
    "CZ": "CZE",
    "DE": "DEU",
    "DK": "DNK",
    "EE": "EST",
    "EL": "GRC",
    "ES": "ESP",
    "FI": "FIN",
    "FR": "FRA",
    "HR": "HRV",
    "HU": "HUN",
    "IE": "IRL",
    "IS": "ISL",
    "IT": "ITA",
    "LT": "LTU",
    "LU": "LUX",
    "LV": "LVA",
    "MT": "MLT",
    "NL": "NLD",
    "NO": "NOR",
    "PL": "POL",
    "PT": "PRT",
    "RO": "ROU",
    "SE": "SWE",
    "SI": "SVN",
    "SK": "SVK",
    "TR": "TUR",
    "UK": "GBR",
}


def load_config(config_path: pathlib.Path) -> dict[str, Any]:
    """Load YAML configuration."""
    with config_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def fetch_csv_text(url: str, timeout: int = 120) -> str:
    """Download CSV text from an HTTP endpoint."""
    headers = {
        "User-Agent": "four-day-workweek-meta/0.1 (reproducible academic research)"
    }
    resp = requests.get(url, headers=headers, timeout=timeout)
    resp.raise_for_status()
    return resp.text


def clean_oecd_hours(raw_csv: str) -> pd.DataFrame:
    """Standardize OECD annual hours CSV into country-year panel columns."""
    df = pd.read_csv(io.StringIO(raw_csv), low_memory=False)
    col_map = {c.lower(): c for c in df.columns}

    ref_col = col_map.get("ref_area")
    time_col = col_map.get("time_period")
    val_col = col_map.get("obs_value")

    if not all([ref_col, time_col, val_col]):
        raise ValueError(
            f"Unexpected OECD schema columns: {list(df.columns)[:15]}"
        )

    keep_cols = [ref_col, time_col, val_col]
    for opt in ["workers", "measure", "unit_measure", "sex", "age", "empstat"]:
        if opt in col_map and col_map[opt] not in keep_cols:
            keep_cols.append(col_map[opt])

    out = df[keep_cols].copy()
    out = out.rename(
        columns={
            ref_col: "iso3_country_code",
            time_col: "data_collection_year",
            val_col: "avg_annual_hours_actually_worked",
        }
    )
    out["data_collection_year"] = pd.to_numeric(
        out["data_collection_year"], errors="coerce"
    )
    out["avg_annual_hours_actually_worked"] = pd.to_numeric(
        out["avg_annual_hours_actually_worked"], errors="coerce"
    )
    out = out.dropna(subset=["iso3_country_code", "data_collection_year"])
    out["data_collection_year"] = out["data_collection_year"].astype(int)
    return out


def clean_eurostat_hours(raw_csv: str) -> pd.DataFrame:
    """Standardize Eurostat lfsa_ewhun2 SDMX-CSV into ISO3-year panel."""
    df = pd.read_csv(io.StringIO(raw_csv), low_memory=False)
    col_map = {c.lower(): c for c in df.columns}

    geo_col = col_map.get("geo")
    time_col = col_map.get("time_period")
    val_col = col_map.get("obs_value")

    if not all([geo_col, time_col, val_col]):
        raise ValueError(
            f"Unexpected Eurostat schema columns: {list(df.columns)[:15]}"
        )

    out = df.copy()
    out["iso3_country_code"] = (
        out[geo_col].astype(str).map(EUROSTAT_GEO_TO_ISO3)
    )
    out = out.rename(
        columns={
            geo_col: "eurostat_geo",
            time_col: "data_collection_year",
            val_col: "avg_usual_weekly_hours",
        }
    )
    out["data_collection_year"] = pd.to_numeric(
        out["data_collection_year"], errors="coerce"
    )
    out["avg_usual_weekly_hours"] = pd.to_numeric(
        out["avg_usual_weekly_hours"], errors="coerce"
    )
    out = out.dropna(subset=["data_collection_year"])
    out["data_collection_year"] = out["data_collection_year"].astype(int)
    return out


def write_manifest(rows: list[dict[str, Any]], output_path: pathlib.Path) -> None:
    """Write audited metadata manifest CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "dataset",
        "identifier",
        "retrieved_date_utc",
        "status",
        "rows_clean",
        "n_iso3_countries",
        "year_min",
        "year_max",
        "raw_file",
        "processed_file",
        "notes",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=pathlib.Path,
        default=pathlib.Path("config/search_config.yaml"),
        help="Path to search_config.yaml",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print endpoints and output paths without making network calls",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="HTTP request timeout in seconds",
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    sources = cfg.get("macro_open_data", {}).get("sources", {})
    oecd_id = sources.get("oecd_annual_hours", {}).get(
        "dataset_id", "OECD.ELS.SAE,DSD_HW@DF_AVG_ANN_HRS_WKD"
    )
    eurostat_doi = sources.get("eurostat_lfsa_ewhun2", {}).get(
        "doi", "https://doi.org/10.2908/lfsa_ewhun2"
    )

    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    raw_dir = pathlib.Path("data/raw")
    proc_dir = pathlib.Path("data/processed")
    manifest_path = pathlib.Path("audited_outputs/tables/macro_data_manifest.csv")

    if args.dry_run:
        print(f"[DRY-RUN] OECD dataset: {oecd_id}")
        print(f"[DRY-RUN] OECD URL: {OECD_SDMX_URL}")
        print(f"[DRY-RUN] Eurostat DOI: {eurostat_doi}")
        print(f"[DRY-RUN] Eurostat URL: {EUROSTAT_SDMX_URL}")
        print(f"[DRY-RUN] Manifest output: {manifest_path}")
        return 0

    raw_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)

    manifest_rows: list[dict[str, Any]] = []

    # 1. OECD annual hours
    oecd_raw_path = raw_dir / f"oecd_annual_hours_{today}.csv"
    oecd_proc_path = proc_dir / "oecd_annual_hours_clean.csv"
    try:
        print(f"Fetching OECD dataset: {oecd_id} ...")
        oecd_text = fetch_csv_text(OECD_SDMX_URL, timeout=args.timeout)
        oecd_raw_path.write_text(oecd_text, encoding="utf-8")
        oecd_df = clean_oecd_hours(oecd_text)
        oecd_df.to_csv(oecd_proc_path, index=False)
        manifest_rows.append(
            {
                "dataset": "oecd_annual_hours",
                "identifier": oecd_id,
                "retrieved_date_utc": today,
                "status": "ok",
                "rows_clean": len(oecd_df),
                "n_iso3_countries": int(oecd_df["iso3_country_code"].nunique()),
                "year_min": int(oecd_df["data_collection_year"].min()),
                "year_max": int(oecd_df["data_collection_year"].max()),
                "raw_file": str(oecd_raw_path),
                "processed_file": str(oecd_proc_path),
                "notes": "SDMX CSV with labels",
            }
        )
        print(f"  -> Saved {len(oecd_df):,} rows to {oecd_proc_path}")
    except Exception as exc:
        print(f"  [ERROR] OECD fetch failed: {exc}", file=sys.stderr)
        manifest_rows.append(
            {
                "dataset": "oecd_annual_hours",
                "identifier": oecd_id,
                "retrieved_date_utc": today,
                "status": "error",
                "rows_clean": 0,
                "n_iso3_countries": 0,
                "year_min": "",
                "year_max": "",
                "raw_file": "",
                "processed_file": "",
                "notes": str(exc)[:200],
            }
        )

    # 2. Eurostat lfsa_ewhun2
    eu_raw_path = raw_dir / f"eurostat_lfsa_ewhun2_{today}.csv"
    eu_proc_path = proc_dir / "eurostat_lfsa_ewhun2_clean.csv"
    try:
        print(f"Fetching Eurostat dataset: {eurostat_doi} ...")
        eu_text = fetch_csv_text(EUROSTAT_SDMX_URL, timeout=args.timeout)
        eu_raw_path.write_text(eu_text, encoding="utf-8")
        eu_df = clean_eurostat_hours(eu_text)
        eu_df.to_csv(eu_proc_path, index=False)
        manifest_rows.append(
            {
                "dataset": "eurostat_lfsa_ewhun2",
                "identifier": eurostat_doi,
                "retrieved_date_utc": today,
                "status": "ok",
                "rows_clean": len(eu_df),
                "n_iso3_countries": int(
                    eu_df["iso3_country_code"].dropna().nunique()
                ),
                "year_min": int(eu_df["data_collection_year"].min()),
                "year_max": int(eu_df["data_collection_year"].max()),
                "raw_file": str(eu_raw_path),
                "processed_file": str(eu_proc_path),
                "notes": "Eurostat SDMX 2.1 CSV (since 2008)",
            }
        )
        print(f"  -> Saved {len(eu_df):,} rows to {eu_proc_path}")
    except Exception as exc:
        print(f"  [ERROR] Eurostat fetch failed: {exc}", file=sys.stderr)
        manifest_rows.append(
            {
                "dataset": "eurostat_lfsa_ewhun2",
                "identifier": eurostat_doi,
                "retrieved_date_utc": today,
                "status": "error",
                "rows_clean": 0,
                "n_iso3_countries": 0,
                "year_min": "",
                "year_max": "",
                "raw_file": "",
                "processed_file": "",
                "notes": str(exc)[:200],
            }
        )

    write_manifest(manifest_rows, manifest_path)
    print(f"Manifest written to {manifest_path}")
    return 0 if all(r["status"] == "ok" for r in manifest_rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
