#!/usr/bin/env python3
"""03f_supplementary_db_search.py

Execute supplementary database recovery on 2026-12-29 to address:
  1. Crossref HTTP 429 gap from the 2026-12-27 initial run (3 focused title batches).
  2. Expanded PubMed v2 query incorporating compressed/10h/12h shift-length terms.

Deduplicates against data/processed/screening_queue_priority.csv and checks direct
database capture across all 14 included reports in audited_outputs/tables/included_studies_table.csv.

Outputs:
  - data/raw/pubmed_expanded_20261229.json (gitignored)
  - data/raw/crossref_recovery_20261229.json (gitignored)
  - audited_outputs/tables/supplementary_db_recovery_summary.csv (tracked)
  - audited_outputs/tables/included_capture_source_matrix.csv (tracked)
"""

from __future__ import annotations

import csv
import json
import pathlib
import re
import time
import requests

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw"
QUEUE_PATH = REPO_ROOT / "data" / "processed" / "screening_queue_priority.csv"
INC_PATH = REPO_ROOT / "audited_outputs" / "tables" / "included_studies_table.csv"
OUT_SUMMARY = REPO_ROOT / "audited_outputs" / "tables" / "supplementary_db_recovery_summary.csv"
OUT_MATRIX = REPO_ROOT / "audited_outputs" / "tables" / "included_capture_source_matrix.csv"

RECOVERY_DATE = "2026-12-29"
HEADERS = {"User-Agent": "four-day-workweek-meta/1.0 (mailto:ky.netch@gmail.com)"}

PUBMED_EXPANDED_TERM = (
    '(("compressed workweek"[tiab] OR "compressed work schedule"[tiab] OR '
    '"compressed work schedules"[tiab] OR "12-hour shift"[tiab] OR "12-hour shifts"[tiab] OR '
    '"12-h shift"[tiab] OR "12-h shifts"[tiab] OR "10-hour shift"[tiab] OR "10-hour shifts"[tiab] OR '
    '"long nursing shifts"[tiab] OR "extending nurse working hours"[tiab] OR '
    '"shift work rosters"[tiab] OR "reduced worktime"[tiab] OR "reduced working hours"[tiab] OR '
    '"four-day workweek"[tiab] OR "4-day workweek"[tiab]) AND '
    '("sleep"[tiab] OR "burnout"[tiab] OR "sickness absence"[tiab] OR "cortisol"[tiab] OR '
    '"overtime"[tiab] OR "fatigue"[tiab] OR "care quality"[tiab] OR "well-being"[tiab] OR '
    '"wellbeing"[tiab] OR "stress"[tiab] OR "productivity"[tiab] OR "radiographers"[tiab]) AND '
    '("2000"[dp]:"2026"[dp]))'
)

CROSSREF_BATCHES = [
    ("wtr_four_day", "four-day workweek OR 4-day workweek OR reduced working hours OR work time reduction"),
    ("compressed_work", "compressed workweek OR compressed work schedule OR compressed work schedules"),
    ("shift_10h_12h", "12-hour shift OR 12-hour shifts OR 10-hour shift OR long nursing shifts OR shift length"),
]


def _norm_doi(doi: str | None) -> str:
    if not doi:
        return ""
    s = str(doi).strip().lower()
    s = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", s)
    return s


def _norm_title(title: str | None) -> str:
    if not title:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", str(title).lower()).strip()


def _get_json_with_retry(url: str, params: dict, max_tries: int = 4) -> tuple[int, dict | None]:
    for attempt in range(max_tries):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=25)
            if r.status_code == 200:
                return 200, r.json()
            if r.status_code in {429, 500, 502, 503, 504}:
                wait = 3.0 * (2 ** attempt)
                print(f"  [WARN] HTTP {r.status_code} on attempt {attempt + 1}/{max_tries}; sleeping {wait:.1f}s")
                time.sleep(wait)
                continue
            print(f"  [WARN] HTTP {r.status_code}: {r.text[:160]}")
            return r.status_code, None
        except requests.RequestException as exc:
            wait = 3.0 * (2 ** attempt)
            print(f"  [WARN] Request error ({exc}) attempt {attempt + 1}/{max_tries}; sleeping {wait:.1f}s")
            time.sleep(wait)
    return 429, None


def fetch_pubmed_expanded() -> list[dict]:
    code, data = _get_json_with_retry(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
        {"db": "pubmed", "term": PUBMED_EXPANDED_TERM, "retmode": "json", "retmax": 1000},
    )
    if code != 200 or not data:
        raise RuntimeError(f"PubMed esearch failed with HTTP {code}")
    ids = data.get("esearchresult", {}).get("idlist", [])
    total = int(data.get("esearchresult", {}).get("count", len(ids)))
    print(f"[PubMed v2] count={total}, fetched_ids={len(ids)}")

    records: list[dict] = []
    for i in range(0, len(ids), 100):
        chunk = ids[i : i + 100]
        scode, sdata = _get_json_with_retry(
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi",
            {"db": "pubmed", "id": ",".join(chunk), "retmode": "json"},
        )
        if scode != 200 or not sdata:
            raise RuntimeError(f"PubMed esummary failed on chunk {i} with HTTP {scode}")
        res = sdata.get("result", {})
        for pid in chunk:
            item = res.get(pid, {})
            doi = ""
            for aid in item.get("articleids", []):
                if aid.get("idtype") == "doi":
                    doi = _norm_doi(aid.get("value"))
                    break
            records.append({
                "pmid": pid,
                "doi": doi,
                "title": item.get("title", ""),
                "venue": item.get("fulljournalname") or item.get("source", ""),
                "pubdate": item.get("pubdate", ""),
            })
        time.sleep(0.35)
    return records


def fetch_crossref_recovery() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for batch_name, query_title in CROSSREF_BATCHES:
        print(f"[Crossref] batch='{batch_name}' ...")
        code, data = _get_json_with_retry(
            "https://api.crossref.org/works",
            {
                "query.title": query_title,
                "filter": "from-pub-date:2000-01-01,until-pub-date:2026-12-31,type:journal-article",
                "rows": 200,
                "select": "DOI,title,issued,container-title",
            },
        )
        items = []
        total_results = 0
        if code == 200 and data:
            msg = data.get("message", {})
            total_results = int(msg.get("total-results", 0))
            for it in msg.get("items", []):
                t_list = it.get("title") or [""]
                c_list = it.get("container-title") or [""]
                yr_parts = (it.get("issued") or {}).get("date-parts") or [[""]]
                items.append({
                    "doi": _norm_doi(it.get("DOI")),
                    "title": t_list[0] if t_list else "",
                    "venue": c_list[0] if c_list else "",
                    "year": str(yr_parts[0][0]) if yr_parts and yr_parts[0] else "",
                })
        print(f"  -> HTTP {code}, total_results={total_results}, retrieved={len(items)}")
        out[batch_name] = {"http_status": code, "total_results": total_results, "items": items}
        time.sleep(1.5)
    return out


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)

    # Load initial 2026-12-27 queue for deduplication
    existing_dois: set[str] = set()
    existing_titles: set[str] = set()
    with QUEUE_PATH.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            d = _norm_doi(row.get("doi"))
            if d:
                existing_dois.add(d)
            t = _norm_title(row.get("title"))
            if t:
                existing_titles.add(t)

    # Load 14 included studies
    included_rows = []
    with INC_PATH.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            included_rows.append(row)
    inc_dois = {_norm_doi(r["doi"]): r["study_id"] for r in included_rows}

    # Fetch supplementary records
    pm_records = fetch_pubmed_expanded()
    (RAW_DIR / "pubmed_expanded_20261229.json").write_text(
        json.dumps({"retrieved_date": RECOVERY_DATE, "term": PUBMED_EXPANDED_TERM, "records": pm_records}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    cr_batches = fetch_crossref_recovery()
    (RAW_DIR / "crossref_recovery_20261229.json").write_text(
        json.dumps({"retrieved_date": RECOVERY_DATE, "batches": cr_batches}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Deduplicate supplementary records against existing queue & internally
    pm_dois = {r["doi"] for r in pm_records if r["doi"]}
    pm_titles = {_norm_title(r["title"]) for r in pm_records if r["title"]}

    cr_all_items = [it for b in cr_batches.values() for it in b["items"]]
    cr_unique_map: dict[str, dict] = {}
    for it in cr_all_items:
        key = it["doi"] or _norm_title(it["title"])
        if key and key not in cr_unique_map:
            cr_unique_map[key] = it
    cr_unique = list(cr_unique_map.values())
    cr_dois = {r["doi"] for r in cr_unique if r["doi"]}
    cr_titles = {_norm_title(r["title"]) for r in cr_unique if r["title"]}

    seen_dois = set(existing_dois)
    seen_titles = set(existing_titles)

    pm_new = 0
    pm_dups = 0
    for r in pm_records:
        d, t = r["doi"], _norm_title(r["title"])
        if (d and d in seen_dois) or (t and t in seen_titles):
            pm_dups += 1
        else:
            pm_new += 1
            if d:
                seen_dois.add(d)
            if t:
                seen_titles.add(t)

    cr_new = 0
    cr_dups = 0
    for r in cr_unique:
        d, t = r["doi"], _norm_title(r["title"])
        if (d and d in seen_dois) or (t and t in seen_titles):
            cr_dups += 1
        else:
            cr_new += 1
            if d:
                seen_dois.add(d)
            if t:
                seen_titles.add(t)

    # Capture matrix for the 14 included reports
    # Load original full-text retrieval source labels from prior run
    prior_db_dois = {
        "10.1038/s41562-025-02259-6",
        "10.1186/s12889-024-19161-x",
        "10.1016/j.shaw.2022.11.001",
        "10.3389/fpubh.2023.1293239",
    }
    matrix_rows = []
    n_any_db = 0
    n_pm_v2 = 0
    n_cr = 0
    n_init_db = 0
    n_chasing_only = 0
    for r in included_rows:
        d = _norm_doi(r["doi"])
        in_init_db = d in prior_db_dois
        in_pm_v2 = d in pm_dois
        in_cr = d in cr_dois
        in_any_db = in_init_db or in_pm_v2 or in_cr
        if in_init_db:
            n_init_db += 1
        if in_pm_v2:
            n_pm_v2 += 1
        if in_cr:
            n_cr += 1
        if in_any_db:
            n_any_db += 1
            capture_class = "database_initial" if in_init_db else "database_expanded_recovery"
        else:
            n_chasing_only += 1
            capture_class = "citation_chasing_only"
        matrix_rows.append([
            r["study_id"], r["trial_cluster_id"], r["schedule_type"], r["doi"],
            int(in_init_db), int(in_pm_v2), int(in_cr), int(in_any_db), capture_class
        ])

    with OUT_MATRIX.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([
            "study_id", "trial_cluster_id", "schedule_type", "doi",
            "in_initial_db_20261227", "in_pubmed_v2_20261229", "in_crossref_20261229",
            "in_any_structured_db", "primary_capture_class"
        ])
        w.writerows(matrix_rows)

    summary_rows = [
        ("pubmed_v2_retrieved", len(pm_records), RECOVERY_DATE, "Expanded WTR + compressed/10h/12h shift PubMed query"),
        ("pubmed_v2_duplicates_vs_initial", pm_dups, RECOVERY_DATE, "Overlapping DOI/title with 2026-12-27 queue"),
        ("pubmed_v2_new_unique", pm_new, RECOVERY_DATE, "Net new PubMed v2 records"),
        ("crossref_batches_http200", sum(1 for b in cr_batches.values() if b["http_status"] == 200), RECOVERY_DATE, "Number of 3 Crossref query.title batches returning HTTP 200"),
        ("crossref_raw_retrieved", len(cr_all_items), RECOVERY_DATE, "Top 200 journal-article hits per Crossref batch"),
        ("crossref_unique_retrieved", len(cr_unique), RECOVERY_DATE, "Deduplicated within Crossref batches"),
        ("crossref_duplicates_vs_prior", cr_dups, RECOVERY_DATE, "Overlapping with 2026-12-27 queue or PubMed v2"),
        ("crossref_new_unique", cr_new, RECOVERY_DATE, "Net new Crossref records"),
        ("supplementary_total_raw", len(pm_records) + len(cr_all_items), RECOVERY_DATE, "PubMed v2 + Crossref raw"),
        ("supplementary_total_new_unique", pm_new + cr_new, RECOVERY_DATE, "Net new unique records added in 2026-12-29 recovery"),
        ("included_captured_initial_db", n_init_db, RECOVERY_DATE, "Of 14 included reports"),
        ("included_captured_pubmed_v2", n_pm_v2, RECOVERY_DATE, "Of 14 included reports"),
        ("included_captured_crossref_recovery", n_cr, RECOVERY_DATE, "Of 14 included reports"),
        ("included_captured_any_structured_db", n_any_db, RECOVERY_DATE, "Union of initial DB + PubMed v2 + Crossref recovery"),
        ("included_citation_chasing_only", n_chasing_only, RECOVERY_DATE, "Captured only via backward/NIJ/repository chasing"),
    ]
    with OUT_SUMMARY.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["metric", "count", "retrieved_date_utc", "notes"])
        w.writerows(summary_rows)

    print(f"\n[DONE] Wrote {OUT_SUMMARY} and {OUT_MATRIX}")
    print(f"       Included capture: initial_db={n_init_db}, pubmed_v2={n_pm_v2}, crossref={n_cr}, any_db={n_any_db}/14, chasing_only={n_chasing_only}/14")
    for row in matrix_rows:
        print(f"       {row[0]:28s} | init={row[4]} pm2={row[5]} cr={row[6]} | {row[8]}")


if __name__ == "__main__":
    main()
