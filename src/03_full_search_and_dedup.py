#!/usr/bin/env python3
"""Run multi-database bibliographic search, deduplication, and PRISMA flow counting.

Sources (zero-cost APIs):
  1. OpenAlex (`https://api.openalex.org/works`, structured `filter=` + `select=`)
  2. PubMed (`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/`)
  3. Crossref (`https://api.crossref.org/works`)

Outputs:
  - Raw merged JSONL (gitignored): data/raw/full_search_<date>.jsonl
  - Deduplicated screening pool (gitignored): data/processed/prisma_screening_pool.csv
  - Audited PRISMA 2020 flow counts (tracked): audited_outputs/tables/prisma_flow_counts.csv

Usage:
  python3 src/03_full_search_and_dedup.py --config config/search_config.yaml
  python3 src/03_full_search_and_dedup.py --config config/search_config.yaml --dry-run
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import os
import pathlib
import re
import time
import xml.etree.ElementTree as ET
from typing import Any

import requests
import yaml


OPENALEX_WORKS_URL = "https://api.openalex.org/works"
OPENALEX_SELECT = (
    "id,doi,title,publication_year,type,language,cited_by_count,"
    "primary_location,authorships,abstract_inverted_index"
)
CROSSREF_WORKS_URL = "https://api.crossref.org/works"
PUBMED_ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
PUBMED_EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"

USER_AGENT = "four-day-workweek-meta/0.1 (reproducible academic research; mailto:research@example.org)"

SOURCE_PRIORITY = {"openalex": 0, "pubmed": 1, "crossref": 2}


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


def normalize_doi(raw_doi: str | None) -> str:
    """Normalize DOI to lowercase bare identifier (e.g., 10.1038/...)."""
    if not raw_doi:
        return ""
    doi = raw_doi.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:"):
        if doi.startswith(prefix):
            doi = doi[len(prefix):]
    return doi.strip()


def normalize_title(raw_title: str | None) -> str:
    """Normalize title to lowercase alphanumeric tokens for fallback deduplication."""
    if not raw_title:
        return ""
    cleaned = html.unescape(raw_title).lower()
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    return " ".join(cleaned.split())


def reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    """Reconstruct plain-text abstract from OpenAlex abstract_inverted_index."""
    if not inverted_index:
        return ""
    pos_to_word: dict[int, str] = {}
    for word, positions in inverted_index.items():
        for pos in positions:
            pos_to_word[pos] = word
    return " ".join(pos_to_word[i] for i in sorted(pos_to_word))


def strip_xml_tags(text: str | None) -> str:
    """Remove JATS/HTML tags from Crossref or PubMed abstracts."""
    if not text:
        return ""
    unescaped = html.unescape(text)
    return " ".join(re.sub(r"<[^>]+>", " ", unescaped).split())


def build_openalex_filter(cfg: dict[str, Any]) -> str:
    """Build structured OpenAlex filter from config/search_config.yaml."""
    lit = cfg.get("literature_search", {})
    year_min = int(lit.get("publication_year_min", 2000))
    year_max = int(lit.get("publication_year_max", 2026))
    terms = lit.get("query_terms", {}).get(
        "intervention",
        ["four-day workweek", "4-day work week", "work time reduction", "reduced working hours", "compressed workweek"],
    )
    expr = "|".join(f'"{t}"' for t in terms)
    return f"title_and_abstract.search:{expr},publication_year:{year_min}-{year_max},type:article|preprint"


def build_pubmed_query(cfg: dict[str, Any]) -> str:
    """Build PubMed boolean query from config/search_config.yaml."""
    lit = cfg.get("literature_search", {})
    year_min = int(lit.get("publication_year_min", 2000))
    year_max = int(lit.get("publication_year_max", 2026))
    terms = lit.get("query_terms", {})
    interv = " OR ".join(f'"{t}"[Title/Abstract]' for t in terms.get("intervention", []))
    outcome = " OR ".join(f'"{t}"[Title/Abstract]' for t in terms.get("outcome", []))
    return f"({interv}) AND ({outcome}) AND ({year_min}:{year_max}[dp])"


def get_with_retry(
    session: requests.Session,
    url: str,
    params: dict[str, Any],
    headers: dict[str, str],
    timeout: int = 60,
    max_retries: int = 5,
) -> requests.Response:
    """GET request with exponential backoff on HTTP 429 and transient 5xx errors."""
    for attempt in range(max_retries + 1):
        resp = session.get(url, params=params, headers=headers, timeout=timeout)
        if resp.status_code not in (429, 500, 502, 503, 504):
            resp.raise_for_status()
            return resp
        if attempt == max_retries:
            resp.raise_for_status()
        retry_after = resp.headers.get("Retry-After")
        wait_sec = float(retry_after) if (retry_after and retry_after.isdigit()) else (2.0 ** (attempt + 1))
        print(f"  [WARN] HTTP {resp.status_code} from {url.split('/')[2]}; retrying in {wait_sec:.0f}s...")
        time.sleep(wait_sec)
    raise RuntimeError("Unreachable")


def fetch_openalex_all(
    cfg: dict[str, Any],
    api_key: str | None,
    max_records: int | None = None,
    sleep_sec: float = 0.25,
) -> list[dict[str, Any]]:
    """Fetch matching records from OpenAlex using cursor pagination."""
    session = requests.Session()
    headers = {"User-Agent": USER_AGENT}
    filter_expr = build_openalex_filter(cfg)
    records: list[dict[str, Any]] = []
    cursor = "*"

    while True:
        per_page = 200
        if max_records is not None:
            remaining = max_records - len(records)
            if remaining <= 0:
                break
            per_page = min(200, remaining)

        params: dict[str, Any] = {
            "filter": filter_expr,
            "select": OPENALEX_SELECT,
            "per-page": per_page,
            "sort": "publication_year:desc",
            "cursor": cursor,
        }
        if api_key:
            params["api_key"] = api_key

        resp = get_with_retry(session, OPENALEX_WORKS_URL, params=params, headers=headers, timeout=60)
        payload = resp.json()
        items = payload.get("results") or []
        if not items:
            break

        for work in items:
            primary_loc = work.get("primary_location") or {}
            source = primary_loc.get("source") or {}
            authorships = work.get("authorships") or []
            authors = [
                (a.get("author") or {}).get("display_name", "")
                for a in authorships
                if (a.get("author") or {}).get("display_name")
            ]
            abstract = reconstruct_abstract(work.get("abstract_inverted_index"))
            records.append(
                {
                    "source_db": "openalex",
                    "source_id": work.get("id", ""),
                    "doi": normalize_doi(work.get("doi")),
                    "publication_year": work.get("publication_year") or "",
                    "title": (work.get("title") or "").replace("\n", " ").strip(),
                    "authors": "; ".join(authors[:10]),
                    "venue": source.get("display_name", "") or "",
                    "work_type": work.get("type", "") or "",
                    "abstract": abstract,
                }
            )

        if max_records is not None and len(records) >= max_records:
            records = records[:max_records]
            break

        next_cursor = (payload.get("meta") or {}).get("next_cursor")
        if not next_cursor:
            break
        cursor = next_cursor
        time.sleep(sleep_sec)

    return records


def fetch_pubmed_all(
    cfg: dict[str, Any],
    max_records: int | None = None,
    sleep_sec: float = 0.35,
) -> list[dict[str, Any]]:
    """Fetch matching records from PubMed E-utilities (esearch + efetch XML)."""
    session = requests.Session()
    headers = {"User-Agent": USER_AGENT}
    query = build_pubmed_query(cfg)
    retmax_cap = max_records if max_records is not None else 5000

    esearch_params = {
        "db": "pubmed",
        "term": query,
        "retmax": retmax_cap,
        "retmode": "json",
    }
    resp = get_with_retry(session, PUBMED_ESEARCH_URL, params=esearch_params, headers=headers, timeout=60)
    pmids = (resp.json().get("esearchresult") or {}).get("idlist") or []
    if max_records is not None:
        pmids = pmids[:max_records]
    if not pmids:
        return []

    records: list[dict[str, Any]] = []
    batch_size = 200
    for i in range(0, len(pmids), batch_size):
        batch = pmids[i : i + batch_size]
        efetch_params = {
            "db": "pubmed",
            "id": ",".join(batch),
            "retmode": "xml",
        }
        fresp = get_with_retry(session, PUBMED_EFETCH_URL, params=efetch_params, headers=headers, timeout=90)
        root = ET.fromstring(fresp.text)

        for art in root.findall(".//PubmedArticle"):
            pmid = art.findtext(".//MedlineCitation/PMID", default="").strip()
            title_el = art.find(".//ArticleTitle")
            title = "".join(title_el.itertext()).strip() if title_el is not None else ""

            abs_parts = []
            for ab in art.findall(".//Abstract/AbstractText"):
                txt = "".join(ab.itertext()).strip()
                if txt:
                    abs_parts.append(txt)
            abstract = " ".join(abs_parts)

            year = (
                art.findtext(".//Journal/JournalIssue/PubDate/Year")
                or art.findtext(".//Journal/JournalIssue/PubDate/MedlineDate", default="")[:4]
            )
            venue = art.findtext(".//Journal/Title", default="") or ""

            doi = ""
            for aid in art.findall(".//ArticleIdList/ArticleId"):
                if aid.attrib.get("IdType") == "doi" and aid.text:
                    doi = normalize_doi(aid.text)
                    break

            authors = []
            for au in art.findall(".//AuthorList/Author"):
                last = au.findtext("LastName", default="").strip()
                fore = au.findtext("ForeName", default="").strip()
                if last:
                    authors.append(f"{fore} {last}".strip())

            records.append(
                {
                    "source_db": "pubmed",
                    "source_id": f"PMID:{pmid}",
                    "doi": doi,
                    "publication_year": int(year) if year.isdigit() else "",
                    "title": title.replace("\n", " ").strip(),
                    "authors": "; ".join(authors[:10]),
                    "venue": venue.strip(),
                    "work_type": "article",
                    "abstract": abstract,
                }
            )
        time.sleep(sleep_sec)

    return records


def fetch_crossref_all(
    cfg: dict[str, Any],
    max_records: int | None = None,
    sleep_sec: float = 1.0,
) -> list[dict[str, Any]]:
    """Fetch matching records from Crossref works API using cursor pagination."""
    lit = cfg.get("literature_search", {})
    year_min = int(lit.get("publication_year_min", 2000))
    year_max = int(lit.get("publication_year_max", 2026))
    terms = lit.get("query_terms", {}).get(
        "intervention",
        ["four-day workweek", "4-day work week", "work time reduction", "reduced working hours", "compressed workweek"],
    )

    session = requests.Session()
    headers = {"User-Agent": USER_AGENT}
    records: list[dict[str, Any]] = []
    seen_dois: set[str] = set()
    cap = max_records if max_records is not None else 1000
    combined_query = " OR ".join(f'"{t}"' for t in terms)

    cursor = "*"
    while len(records) < cap:
        rows = min(200, cap - len(records))
        params = {
            "query.bibliographic": combined_query,
            "filter": (
                f"from-pub-date:{year_min}-01-01,"
                f"until-pub-date:{year_max}-12-31,"
                "type:journal-article,type:posted-content"
            ),
            "select": "DOI,title,author,published-print,published-online,container-title,abstract,type",
            "rows": rows,
            "cursor": cursor,
        }
        resp = get_with_retry(session, CROSSREF_WORKS_URL, params=params, headers=headers, timeout=60)
        msg = resp.json().get("message") or {}
        items = msg.get("items") or []
        if not items:
            break

        for item in items:
            doi = normalize_doi(item.get("DOI"))
            if doi and doi in seen_dois:
                continue
            if doi:
                seen_dois.add(doi)

            titles = item.get("title") or []
            title = titles[0] if titles else ""
            pub = item.get("published-print") or item.get("published-online") or {}
            date_parts = (pub.get("date-parts") or [[]])[0]
            year = date_parts[0] if date_parts else ""

            authors = []
            for au in item.get("author") or []:
                full = f"{au.get('given', '')} {au.get('family', '')}".strip()
                if full:
                    authors.append(full)

            venues = item.get("container-title") or []
            records.append(
                {
                    "source_db": "crossref",
                    "source_id": doi or title[:60],
                    "doi": doi,
                    "publication_year": year,
                    "title": strip_xml_tags(title),
                    "authors": "; ".join(authors[:10]),
                    "venue": venues[0] if venues else "",
                    "work_type": item.get("type", "") or "",
                    "abstract": strip_xml_tags(item.get("abstract")),
                }
            )
            if len(records) >= cap:
                break

        next_cursor = msg.get("next-cursor")
        if not next_cursor or next_cursor == cursor:
            break
        cursor = next_cursor
        time.sleep(sleep_sec)

    return records


def deduplicate_records(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Deduplicate records by normalized DOI, then normalized title + year."""
    ordered = sorted(
        records,
        key=lambda r: SOURCE_PRIORITY.get(r.get("source_db", ""), 99),
    )
    by_key: dict[str, dict[str, Any]] = {}
    duplicates_removed = 0

    for rec in ordered:
        doi = normalize_doi(rec.get("doi"))
        norm_title = normalize_title(rec.get("title"))
        year = str(rec.get("publication_year") or "")
        if doi:
            key = f"doi:{doi}"
        elif norm_title:
            key = f"title:{norm_title}:{year}"
        else:
            key = f"id:{rec.get('source_db')}:{rec.get('source_id')}"

        if key in by_key:
            duplicates_removed += 1
            existing = by_key[key]
            sources = set(existing.get("all_sources", [existing["source_db"]]))
            sources.add(rec["source_db"])
            existing["all_sources"] = sorted(sources)
            if not existing.get("abstract") and rec.get("abstract"):
                existing["abstract"] = rec["abstract"]
        else:
            item = dict(rec)
            item["doi"] = doi
            item["all_sources"] = [rec["source_db"]]
            by_key[key] = item

    return list(by_key.values()), duplicates_removed


def classify_prescreen(record: dict[str, Any], cfg: dict[str, Any]) -> str:
    """Assign transparent pre-screening priority flag without dropping records."""
    terms = cfg.get("literature_search", {}).get("query_terms", {})
    interv_terms = [t.lower() for t in terms.get("intervention", [])]
    outcome_terms = [t.lower() for t in terms.get("outcome", [])]
    design_terms = [t.lower() for t in terms.get("design", [])]

    blob = f"{record.get('title', '')} {record.get('abstract', '')}".lower()
    has_interv = any(t in blob for t in interv_terms)
    has_outcome = any(t in blob for t in outcome_terms)
    has_design = any(t in blob for t in design_terms)

    if has_interv and has_outcome and has_design:
        return "likely_relevant"
    if has_interv and (has_outcome or has_design):
        return "needs_review"
    return "low_priority"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=pathlib.Path,
        default=pathlib.Path("config/search_config.yaml"),
        help="Path to search_config.yaml",
    )
    parser.add_argument(
        "--dotenv",
        type=pathlib.Path,
        default=pathlib.Path(".env"),
        help="Optional path to .env file containing OPENALEX_API_KEY",
    )
    parser.add_argument(
        "--max-per-source",
        type=int,
        default=None,
        help="Optional cap per database (useful for quick smoke runs)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print structured queries without calling external APIs",
    )
    args = parser.parse_args()

    load_dotenv_if_present(args.dotenv)
    cfg = load_config(args.config)
    api_key = os.environ.get("OPENALEX_API_KEY") or None

    if args.dry_run:
        print(f"[DRY-RUN] OpenAlex filter: {build_openalex_filter(cfg)}")
        print(f"[DRY-RUN] PubMed query: {build_pubmed_query(cfg)}")
        print(f"[DRY-RUN] OpenAlex API key configured: {bool(api_key)}")
        return 0

    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    raw_dir = pathlib.Path("data/raw")
    proc_dir = pathlib.Path("data/processed")
    flow_path = pathlib.Path("audited_outputs/tables/prisma_flow_counts.csv")
    raw_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)
    flow_path.parent.mkdir(parents=True, exist_ok=True)

    errors: dict[str, str] = {}

    print("1/3 Querying OpenAlex ...")
    try:
        oa_records = fetch_openalex_all(cfg, api_key=api_key, max_records=args.max_per_source)
        print(f"  -> OpenAlex retrieved: {len(oa_records)}")
    except Exception as exc:
        oa_records = []
        errors["openalex"] = str(exc)
        print(f"  [WARN] OpenAlex failed: {exc}")

    print("2/3 Querying PubMed ...")
    try:
        pm_records = fetch_pubmed_all(cfg, max_records=args.max_per_source)
        print(f"  -> PubMed retrieved: {len(pm_records)}")
    except Exception as exc:
        pm_records = []
        errors["pubmed"] = str(exc)
        print(f"  [WARN] PubMed failed: {exc}")

    print("3/3 Querying Crossref ...")
    try:
        cr_records = fetch_crossref_all(cfg, max_records=args.max_per_source)
        print(f"  -> Crossref retrieved: {len(cr_records)}")
    except Exception as exc:
        cr_records = []
        errors["crossref"] = str(exc)
        print(f"  [WARN] Crossref failed: {exc}")

    all_raw = oa_records + pm_records + cr_records
    if not all_raw and errors:
        print(f"[ERROR] All bibliographic sources failed: {errors}")
        return 1
    raw_path = raw_dir / f"full_search_{today}.jsonl"
    with raw_path.open("w", encoding="utf-8") as fh:
        for rec in all_raw:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    deduped, dup_count = deduplicate_records(all_raw)
    for idx, rec in enumerate(deduped, start=1):
        rec["record_id"] = f"REC_{idx:05d}"
        rec["auto_screen_flag"] = classify_prescreen(rec, cfg)
        rec["all_sources_str"] = ";".join(rec.get("all_sources", []))

    pool_path = proc_dir / "prisma_screening_pool.csv"
    pool_fields = [
        "record_id",
        "source_db",
        "all_sources_str",
        "source_id",
        "doi",
        "publication_year",
        "title",
        "authors",
        "venue",
        "work_type",
        "auto_screen_flag",
        "abstract",
        "screen_decision",
        "exclude_reason",
        "schedule_type_hint",
        "notes",
    ]
    with pool_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=pool_fields)
        writer.writeheader()
        for rec in deduped:
            writer.writerow(
                {
                    "record_id": rec["record_id"],
                    "source_db": rec["source_db"],
                    "all_sources_str": rec["all_sources_str"],
                    "source_id": rec["source_id"],
                    "doi": rec["doi"],
                    "publication_year": rec["publication_year"],
                    "title": rec["title"],
                    "authors": rec["authors"],
                    "venue": rec["venue"],
                    "work_type": rec["work_type"],
                    "auto_screen_flag": rec["auto_screen_flag"],
                    "abstract": (rec.get("abstract") or "").replace("\n", " "),
                    "screen_decision": "",
                    "exclude_reason": "",
                    "schedule_type_hint": "",
                    "notes": "",
                }
            )

    flag_counts = {
        "likely_relevant": sum(1 for r in deduped if r["auto_screen_flag"] == "likely_relevant"),
        "needs_review": sum(1 for r in deduped if r["auto_screen_flag"] == "needs_review"),
        "low_priority": sum(1 for r in deduped if r["auto_screen_flag"] == "low_priority"),
    }

    flow_rows = [
        ("retrieved_openalex", len(oa_records)),
        ("retrieved_pubmed", len(pm_records)),
        ("retrieved_crossref", len(cr_records)),
        ("retrieved_total", len(all_raw)),
        ("duplicates_removed", dup_count),
        ("unique_records_to_screen", len(deduped)),
        ("prescreen_likely_relevant", flag_counts["likely_relevant"]),
        ("prescreen_needs_review", flag_counts["needs_review"]),
        ("prescreen_low_priority", flag_counts["low_priority"]),
    ]
    with flow_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["prisma_stage", "count", "retrieved_date_utc"])
        for stage, cnt in flow_rows:
            writer.writerow([stage, cnt, today])

    print(f"\nDeduplicated pool: {len(deduped)} unique records ({dup_count} duplicates removed)")
    print(f"Pre-screen flags: {flag_counts}")
    print(f"Screening pool saved to: {pool_path}")
    print(f"PRISMA flow counts saved to: {flow_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
