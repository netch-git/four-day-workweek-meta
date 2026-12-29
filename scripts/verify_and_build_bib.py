#!/usr/bin/env python3
"""verify_and_build_bib.py

Build 100% API-verified manuscript/references.bib and
audited_outputs/tables/doi_verification_log.csv using:
  - OpenAlex batch DOI API (primary, fast, no 429)
  - DataCite REST API (for dataset DOIs such as Eurostat)
  - Crossref API fallback (with gentle backoff)

Zero hallucination policy: every DOI entry written to references.bib must be
confirmed live from OpenAlex, DataCite, or Crossref. Non-DOI primary sources
(OECD SDMX endpoint and NIJ Grant 237330 technical report PDF) are explicitly
tagged 'no_doi_official_source'.
"""

from __future__ import annotations

import csv
import pathlib
import re
import time
import requests

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
BIB_PATH = REPO_ROOT / "manuscript" / "references.bib"
LOG_PATH = REPO_ROOT / "audited_outputs" / "tables" / "doi_verification_log.csv"

# (citekey, doi, category)
DOI_TARGETS = [
    # 14 Included primary empirical reports
    ("Fan2025NHB", "10.1038/s41562-025-02259-6", "included_study"),
    ("Schiller2017SJWEH", "10.5271/sjweh.3610", "included_study"),
    ("Mullens2024BMC", "10.1186/s12889-024-19161-x", "included_study"),
    ("LeeKawachi2023SHAW", "10.1016/j.shaw.2022.11.001", "included_study"),
    ("SeibtKreuzfeld2023FPH", "10.3389/fpubh.2023.1293239", "included_study"),
    ("Amendola2011JEC", "10.1007/s11292-011-9135-7", "included_study"),
    ("Puttonen2022IH", "10.2486/indhealth.2021-0052", "included_study"),
    ("Shochat2019CS", "10.3390/clockssleep1020020", "included_study"),
    ("Casjens2022aPLOS", "10.1371/journal.pone.0262049", "included_study"),
    ("Casjens2022bPNE", "10.1016/j.psyneuen.2022.105858", "included_study"),
    ("RodriguezSantana2020IJNS", "10.1016/j.ijnurstu.2020.103611", "included_study"),
    ("DallOra2019JONM", "10.1111/jonm.12643", "included_study"),
    ("Ooi2021RAD", "10.1016/j.radi.2020.11.007", "included_study"),
    ("Bernstrom2026HSI", "10.1177/11786329261471203", "included_study"),
    # Methodological anchors
    ("Viechtbauer2010", "10.18637/jss.v036.i03", "methodological"),
    ("PustejovskyTipton2022", "10.1007/s11121-021-01246-3", "methodological"),
    ("Morris2008", "10.1177/1094428106291059", "methodological"),
    ("Hedges1981", "10.3102/10769986006002107", "methodological"),
    ("Becker1988", "10.1111/j.2044-8317.1988.tb00901.x", "methodological"),
    ("Chinn2000", "10.1002/1097-0258(20001130)19:22<3127::AID-SIM784>3.0.CO;2-M", "methodological"),
    ("Page2021PRISMA", "10.1136/bmj.n71", "methodological"),
    ("Sterne2019RoB2", "10.1136/bmj.l4898", "methodological"),
    ("Sterne2016ROBINSI", "10.1136/bmj.i4919", "methodological"),
    # Reviews & substantive anchors
    ("Campbell2024", "10.1007/s11301-023-00347-3", "review_context"),
    ("Voglino2022", "10.1136/bmjopen-2021-051131", "review_context"),
    ("Utzet2026SJWEH", "10.5271/sjweh.4266", "review_context"),
    ("Bernstrom2025IAOEH", "10.1007/s00420-025-02153-8", "review_context"),
    ("Lindfors2022", "10.1080/19012276.2022.2138516", "review_context"),
    ("vonThieleSchwarz2008", "10.5271/sjweh.1227", "review_context"),
    ("BarckHolst2019", "10.1080/13691457.2019.1656171", "review_context"),
    ("MuehlKorunka2024", "10.1080/1359432x.2024.2379061", "review_context"),
    ("SonnentagFritz2007", "10.1037/1076-8998.12.3.204", "review_context"),
    ("FacerWadsworth2008", "10.1177/0734371X08315138", "audit_borderline"),
    # Dataset DOI (DataCite)
    ("EurostatLFSA", "10.2908/lfsa_ewhun2", "dataset"),
]

# Issue-year overrides when APIs return advance-online year instead of print issue year
YEAR_OVERRIDES = {
    "Puttonen2022IH": "2022",  # Industrial Health Vol. 60, Issue 2 (2022), pp. 146-153
}

HEADERS = {"User-Agent": "four-day-workweek-meta/1.0 (https://github.com/netch-git/four-day-workweek-meta)"}


def _fix_mojibake(s: str) -> str:
    """Repair common UTF-8-decoded-as-CP1252/Latin-1 mojibake from upstream APIs."""
    if not s or not any(tok in s for tok in ("Ã", "Â", "â€")):
        return s
    for enc in ("cp1252", "latin-1"):
        try:
            fixed = s.encode(enc).decode("utf-8")
            if fixed != s:
                return fixed
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
    return s


def _normalize_surname(surname: str) -> str:
    """Convert ALL-CAPS surnames (e.g. PUTTONEN, HÄRMÄ) to title case while preserving mixed case."""
    if len(surname) >= 3 and surname.isupper():
        return "-".join(part.capitalize() for part in surname.split("-"))
    return surname


def _bib_escape(s: str) -> str:
    if not s:
        return ""
    s = _fix_mojibake(s)
    s = s.replace("&amp;", "&").replace("<i>", "").replace("</i>", "").replace("<b>", "").replace("</b>", "")
    s = s.replace("\u2010", "-").replace("\u2013", "--").replace("\u2014", "---").replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_")
    return re.sub(r"\s+", " ", s).strip()


def _format_author_openalex(authorships: list) -> str:
    names = []
    for a in authorships:
        dn = (a.get("author") or {}).get("display_name") or a.get("raw_author_name") or ""
        dn = _fix_mojibake(dn).strip()
        if not dn:
            continue
        parts = dn.split()
        if len(parts) >= 2:
            surname = _normalize_surname(parts[-1])
            given = " ".join(parts[:-1])
            names.append(f"{surname}, {given}")
        else:
            names.append(_normalize_surname(dn))
    return " and ".join(names)


def fetch_openalex_batch(dois: list[str]) -> dict[str, dict]:
    found = {}
    for i in range(0, len(dois), 15):
        chunk = dois[i : i + 15]
        flt = "doi:" + "|".join(chunk)
        for attempt in range(3):
            try:
                r = requests.get(
                    "https://api.openalex.org/works",
                    params={
                        "filter": flt,
                        "per-page": 50,
                        "select": "doi,title,publication_year,authorships,biblio,primary_location,type",
                    },
                    headers=HEADERS,
                    timeout=25,
                )
                if r.status_code == 200:
                    for w in r.json().get("results", []):
                        d = (w.get("doi") or "").replace("https://doi.org/", "").lower()
                        if d:
                            found[d] = w
                    break
                time.sleep(2.0 * (attempt + 1))
            except requests.RequestException:
                time.sleep(2.0 * (attempt + 1))
        time.sleep(0.4)
    return found


def fetch_datacite(doi: str) -> dict | None:
    try:
        r = requests.get(f"https://api.datacite.org/dois/{doi}", headers=HEADERS, timeout=20)
        if r.status_code == 200:
            return r.json().get("data", {}).get("attributes", {})
    except requests.RequestException:
        pass
    return None


def fetch_crossref(doi: str) -> dict | None:
    for attempt in range(2):
        try:
            r = requests.get(f"https://api.crossref.org/works/{doi}", headers=HEADERS, timeout=20)
            if r.status_code == 200:
                return r.json().get("message", {})
            time.sleep(2.0 * (attempt + 1))
        except requests.RequestException:
            time.sleep(2.0)
    return None


def main() -> None:
    BIB_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    oa_data = fetch_openalex_batch([d for _, d, _ in DOI_TARGETS])
    bib_entries = []
    log_rows = []
    missing = []

    for citekey, doi, cat in DOI_TARGETS:
        dl = doi.lower()
        entry_str = ""
        status = "unverified"
        title_out = ""
        year_out = ""
        journal_out = ""

        if dl in oa_data:
            w = oa_data[dl]
            title_out = _bib_escape(w.get("title") or "")
            year_out = YEAR_OVERRIDES.get(citekey, str(w.get("publication_year") or ""))
            author_str = _bib_escape(_format_author_openalex(w.get("authorships") or []))
            src = ((w.get("primary_location") or {}).get("source") or {})
            journal_out = _bib_escape(src.get("display_name") or "")
            bib = w.get("biblio") or {}
            vol = bib.get("volume") or ""
            iss = bib.get("issue") or ""
            fp = bib.get("first_page") or ""
            lp = bib.get("last_page") or ""
            pages = f"{fp}--{lp}" if (fp and lp and fp != lp) else (fp or "")

            fields = [
                f"  author = {{{author_str}}}",
                f"  title = {{{{{title_out}}}}}",
                f"  journal = {{{journal_out}}}",
                f"  year = {{{year_out}}}",
            ]
            if vol:
                fields.append(f"  volume = {{{vol}}}")
            if iss:
                fields.append(f"  number = {{{iss}}}")
            if pages:
                fields.append(f"  pages = {{{pages}}}")
            fields.append(f"  doi = {{{doi}}}")
            entry_str = f"@article{{{citekey},\n" + ",\n".join(fields) + "\n}"
            status = "verified_openalex"

        elif cat == "dataset":
            dc = fetch_datacite(doi)
            if dc:
                titles = dc.get("titles") or []
                en_title = next((t["title"] for t in titles if str(t.get("lang", "")).lower().startswith("en")), titles[0]["title"] if titles else "")
                title_out = _bib_escape(en_title)
                year_out = YEAR_OVERRIDES.get(citekey, str(dc.get("publicationYear") or "2025"))
                journal_out = _bib_escape(dc.get("publisher") or "Eurostat")
                entry_str = (
                    f"@misc{{{citekey},\n"
                    f"  author = {{{journal_out}}},\n"
                    f"  title = {{{{{title_out}}}}},\n"
                    f"  year = {{{year_out}}},\n"
                    f"  publisher = {{{journal_out}}},\n"
                    f"  doi = {{{doi}}},\n"
                    f"  note = {{Dataset lfsa\\_ewhun2; snapshot retrieved 2026-12-27}}\n"
                    f"}}"
                )
                status = "verified_datacite"

        if not entry_str:
            cr = fetch_crossref(doi)
            if cr:
                title_out = _bib_escape((cr.get("title") or [""])[0])
                yr = (cr.get("published-print") or cr.get("published-online") or cr.get("issued") or {}).get("date-parts", [[""]])[0][0]
                year_out = YEAR_OVERRIDES.get(citekey, str(yr))
                auths = " and ".join(
                    f"{_normalize_surname(_fix_mojibake(a.get('family', '')))}, {_fix_mojibake(a.get('given', ''))}".strip(", ")
                    for a in (cr.get("author") or [])
                )
                journal_out = _bib_escape((cr.get("container-title") or [""])[0])
                vol = cr.get("volume") or ""
                iss = cr.get("issue") or ""
                pages = _bib_escape(cr.get("page") or "")
                fields = [
                    f"  author = {{{_bib_escape(auths)}}}",
                    f"  title = {{{{{title_out}}}}}",
                    f"  journal = {{{journal_out}}}",
                    f"  year = {{{year_out}}}",
                ]
                if vol:
                    fields.append(f"  volume = {{{vol}}}")
                if iss:
                    fields.append(f"  number = {{{iss}}}")
                if pages:
                    fields.append(f"  pages = {{{pages}}}")
                fields.append(f"  doi = {{{doi}}}")
                entry_str = f"@article{{{citekey},\n" + ",\n".join(fields) + "\n}"
                status = "verified_crossref"

        if not entry_str:
            missing.append((citekey, doi))
        else:
            bib_entries.append(entry_str)

        log_rows.append([citekey, cat, doi, status, year_out, journal_out, title_out])

    # Append official non-DOI primary sources (OECD SDMX dataset & NIJ technical report PDF)
    bib_entries.append(
        "@techreport{Amendola2011NIJReport,\n"
        "  author = {Amendola, Karen L. and Weisburd, David and Hamilton, Edwin E. and Jones, Greg and Slipka, Meghan},\n"
        "  title = {{The Impact of Shift Length in Policing on Performance, Health, Quality of Life, Sleep, Fatigue, and Extra-Duty Employment}},\n"
        "  institution = {Police Foundation; U.S. Department of Justice, National Institute of Justice},\n"
        "  year = {2011},\n"
        "  number = {Grant 2005-FS-BX-0057; NCJ 237330},\n"
        "  url = {https://www.ojp.gov/pdffiles1/nij/grants/237330.pdf}\n"
        "}"
    )
    log_rows.append([
        "Amendola2011NIJReport", "official_report", "", "no_doi_official_source",
        "2011", "NIJ / Police Foundation",
        "The Impact of Shift Length in Policing (NCJ 237330 PDF)"
    ])

    bib_entries.append(
        "@misc{OECDAverageHours,\n"
        "  author = {{OECD}},\n"
        "  title = {{Average Annual Hours Actually Worked per Worker (SDMX Dataset OECD.ELS.SAE, DSD\\_HW@DF\\_AVG\\_ANN\\_HRS\\_WKD)}},\n"
        "  year = {2026},\n"
        "  publisher = {Organisation for Economic Co-operation and Development},\n"
        "  url = {https://sdmx.oecd.org/public/rest/data/OECD.ELS.SAE,DSD_HW@DF_AVG_ANN_HRS_WKD/},\n"
        "  note = {Snapshot retrieved 2026-12-27; 2,308 country-year observations, 46 ISO3 economies, 2000--2025}\n"
        "}"
    )
    log_rows.append([
        "OECDAverageHours", "dataset", "", "no_doi_official_source",
        "2026", "OECD SDMX",
        "Average Annual Hours Actually Worked per Worker (DF_AVG_ANN_HRS_WKD)"
    ])

    BIB_PATH.write_text("\n\n".join(bib_entries) + "\n", encoding="utf-8")
    with LOG_PATH.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["citekey", "category", "doi", "verification_status", "year", "venue_or_publisher", "title"])
        w.writerows(log_rows)

    print(f"[DONE] Wrote {BIB_PATH} ({len(bib_entries)} entries) and {LOG_PATH} ({len(log_rows)} rows).")
    if missing:
        print(f"[ERROR] Unverified DOIs: {missing}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
