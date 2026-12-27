#!/usr/bin/env python3
"""Retrieve candidate primary studies from OpenAlex API using structured filter + select.

Adheres to GEMINI.md rules:
  - Endpoint: https://api.openalex.org/works
  - Reads OPENALEX_API_KEY from environment (or .env) without printing/logging it
  - Uses structured `filter=` and minimal `select=` rather than broad `search=`
  - Supports `--mode pilot` (default, 20 records) and `--mode full` (cursor pagination)

Outputs:
  - Raw JSONL (gitignored): data/raw/openalex_<mode>_<date>.jsonl
  - Processed screening CSV (gitignored): data/processed/openalex_<mode>_records.csv
  - Audited retrieval summary (tracked): audited_outputs/tables/openalex_retrieval_summary.csv

Usage:
  python3 src/02_openalex_pilot.py --config config/search_config.yaml --mode pilot
  python3 src/02_openalex_pilot.py --config config/search_config.yaml --mode pilot --dry-run
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import pathlib
import time
from typing import Any

import requests
import yaml


OPENALEX_WORKS_URL = "https://api.openalex.org/works"
SELECT_FIELDS = (
    "id,doi,title,publication_year,type,language,cited_by_count,"
    "primary_location,authorships,abstract_inverted_index"
)


def load_config(config_path: pathlib.Path) -> dict[str, Any]:
    """Load YAML configuration."""
    with config_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_dotenv_if_present(dotenv_path: pathlib.Path) -> None:
    """Populate os.environ from a local .env file without overriding existing vars."""
    if not dotenv_path.is_file():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    """Reconstruct plain-text abstract from OpenAlex abstract_inverted_index."""
    if not inverted_index:
        return ""
    pos_to_word: dict[int, str] = {}
    for word, positions in inverted_index.items():
        for pos in positions:
            pos_to_word[pos] = word
    return " ".join(pos_to_word[i] for i in sorted(pos_to_word))


def build_openalex_filter(cfg: dict[str, Any]) -> str:
    """Build structured OpenAlex filter string from config/search_config.yaml."""
    lit = cfg.get("literature_search", {})
    year_min = int(lit.get("publication_year_min", 2000))
    year_max = int(lit.get("publication_year_max", 2026))
    terms = lit.get("query_terms", {})

    intervention_terms = terms.get(
        "intervention",
        ["four-day workweek", "4-day work week", "work time reduction"],
    )
    # Quote multi-word phrases and combine with OR inside title_and_abstract.search filter.
    intervention_expr = "|".join(f'"{t}"' for t in intervention_terms)
    return (
        f"title_and_abstract.search:{intervention_expr},"
        f"publication_year:{year_min}-{year_max},"
        "type:article|preprint"
    )


def extract_record(work: dict[str, Any]) -> dict[str, Any]:
    """Flatten one OpenAlex work JSON object into a screening CSV row."""
    primary_loc = work.get("primary_location") or {}
    source = primary_loc.get("source") or {}
    authorships = work.get("authorships") or []
    author_names = [
        (a.get("author") or {}).get("display_name", "")
        for a in authorships
        if (a.get("author") or {}).get("display_name")
    ]
    abstract = reconstruct_abstract(work.get("abstract_inverted_index"))
    return {
        "openalex_id": work.get("id", ""),
        "doi": work.get("doi", "") or "",
        "publication_year": work.get("publication_year", ""),
        "title": (work.get("title") or "").replace("\n", " ").strip(),
        "authors": "; ".join(author_names[:10]),
        "venue": source.get("display_name", "") or "",
        "type": work.get("type", "") or "",
        "language": work.get("language", "") or "",
        "cited_by_count": work.get("cited_by_count", 0),
        "has_abstract": int(bool(abstract)),
        "abstract_snippet": abstract[:300].replace("\n", " "),
        "screen_decision": "",
        "schedule_type_hint": "",
        "notes": "",
    }


def fetch_works(
    filter_expr: str,
    mode: str,
    pilot_limit: int,
    api_key: str | None,
    sleep_sec: float = 0.25,
) -> list[dict[str, Any]]:
    """Query OpenAlex works endpoint."""
    session = requests.Session()
    headers = {
        "User-Agent": "four-day-workweek-meta/0.1 (reproducible academic research)"
    }
    results: list[dict[str, Any]] = []
    cursor = "*"

    while True:
        per_page = min(pilot_limit, 50) if mode == "pilot" else 200
        params: dict[str, Any] = {
            "filter": filter_expr,
            "select": SELECT_FIELDS,
            "per-page": per_page,
            "sort": "publication_year:desc",
            "cursor": cursor,
        }
        if api_key:
            params["api_key"] = api_key

        resp = session.get(
            OPENALEX_WORKS_URL, params=params, headers=headers, timeout=60
        )
        resp.raise_for_status()
        payload = resp.json()
        page_items = payload.get("results") or []
        if not page_items:
            break

        results.extend(page_items)
        if mode == "pilot" and len(results) >= pilot_limit:
            results = results[:pilot_limit]
            break

        next_cursor = (payload.get("meta") or {}).get("next_cursor")
        if not next_cursor:
            break
        cursor = next_cursor
        time.sleep(sleep_sec)

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=pathlib.Path,
        default=pathlib.Path("config/search_config.yaml"),
        help="Path to search_config.yaml",
    )
    parser.add_argument(
        "--mode",
        choices=["pilot", "full"],
        default=None,
        help="Override project.mode in config",
    )
    parser.add_argument(
        "--pilot-limit",
        type=int,
        default=20,
        help="Maximum records to fetch in pilot mode",
    )
    parser.add_argument(
        "--dotenv",
        type=pathlib.Path,
        default=pathlib.Path(".env"),
        help="Optional path to .env file containing OPENALEX_API_KEY",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print structured filter and select parameters without API calls",
    )
    args = parser.parse_args()

    load_dotenv_if_present(args.dotenv)
    cfg = load_config(args.config)
    mode = args.mode or cfg.get("project", {}).get("mode", "pilot")
    filter_expr = build_openalex_filter(cfg)
    api_key = os.environ.get("OPENALEX_API_KEY") or None

    if args.dry_run:
        print(f"[DRY-RUN] mode={mode}")
        print(f"[DRY-RUN] endpoint={OPENALEX_WORKS_URL}")
        print(f"[DRY-RUN] filter={filter_expr}")
        print(f"[DRY-RUN] select={SELECT_FIELDS}")
        print(f"[DRY-RUN] api_key_configured={bool(api_key)}")
        return 0

    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    raw_dir = pathlib.Path("data/raw")
    proc_dir = pathlib.Path("data/processed")
    summary_path = pathlib.Path("audited_outputs/tables/openalex_retrieval_summary.csv")
    raw_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    print(
        f"Querying OpenAlex ({mode} mode, api_key_configured={bool(api_key)}) ..."
    )
    works = fetch_works(
        filter_expr=filter_expr,
        mode=mode,
        pilot_limit=args.pilot_limit,
        api_key=api_key,
    )

    raw_path = raw_dir / f"openalex_{mode}_{today}.jsonl"
    with raw_path.open("w", encoding="utf-8") as fh:
        for work in works:
            fh.write(json.dumps(work, ensure_ascii=False) + "\n")

    records = [extract_record(w) for w in works]
    csv_path = proc_dir / f"openalex_{mode}_records.csv"
    fieldnames = [
        "openalex_id",
        "doi",
        "publication_year",
        "title",
        "authors",
        "venue",
        "type",
        "language",
        "cited_by_count",
        "has_abstract",
        "abstract_snippet",
        "screen_decision",
        "schedule_type_hint",
        "notes",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    with_doi = sum(1 for r in records if r["doi"])
    with_abs = sum(1 for r in records if r["has_abstract"])
    with summary_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "retrieved_date_utc",
                "mode",
                "n_records",
                "n_with_doi",
                "n_with_abstract",
                "filter_expr",
                "raw_file",
                "processed_file",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "retrieved_date_utc": today,
                "mode": mode,
                "n_records": len(records),
                "n_with_doi": with_doi,
                "n_with_abstract": with_abs,
                "filter_expr": filter_expr,
                "raw_file": str(raw_path),
                "processed_file": str(csv_path),
            }
        )

    print(f"  -> Retrieved {len(records)} records (DOI: {with_doi}, abstract: {with_abs})")
    print(f"  -> Raw JSONL: {raw_path}")
    print(f"  -> Screening CSV: {csv_path}")
    print(f"  -> Summary: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
