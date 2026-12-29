#!/usr/bin/env python3
"""audit_manuscript.py — v3 Strict Self-Audit for Quarto/Markdown manuscripts.

Rules ported faithfully from netch-git/ai-rhetoric-vs-substance:
  1. Single-part title (no colon, em-dash, en-dash, or spaced hyphen)
  2. Abstract word count strictly 150-250 words
  3. Zero first-person plural pronouns (we/our/ours) in single-author prose
  4. Zero Gen-1 focal AI markers (12 regexes in config/lexicons.yaml)
  5. Zero cliché implication markers (8 regexes in config/lexicons.yaml)
  6. Zero banned hidden AI syntactic tells (16 phrases in config/lexicons.yaml)
  7. Zero unresolved placeholders & optional AUDIT_FORBIDDEN_DOMAINS check
  8. 100% @citekey coverage against manuscript/references.bib (when provided)
  9. Diagnostic prose word count and sentence length mean / SD
"""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import statistics
import sys
from typing import Dict, List, Set

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_LEXICONS = REPO_ROOT / "config" / "lexicons.yaml"


def load_lexicons(path: pathlib.Path = DEFAULT_LEXICONS) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def split_frontmatter(text: str) -> tuple[str, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, flags=re.DOTALL)
    if not m:
        return "", text
    return m.group(1), text[m.end() :]


def extract_title(frontmatter: str) -> str:
    if not frontmatter:
        return ""
    try:
        meta = yaml.safe_load(frontmatter) or {}
        if isinstance(meta, dict):
            return str(meta.get("title", "") or "").strip()
    except yaml.YAMLError:
        pass
    m = re.search(r'^title:\s*"?(.*?)"?\s*$', frontmatter, flags=re.MULTILINE)
    return m.group(1).strip() if m else ""


def extract_subtitle(frontmatter: str) -> str:
    if not frontmatter:
        return ""
    try:
        meta = yaml.safe_load(frontmatter) or {}
        if isinstance(meta, dict):
            return str(meta.get("subtitle", "") or "").strip()
    except yaml.YAMLError:
        pass
    return ""


def extract_abstract_text(text: str) -> str:
    fm, _ = split_frontmatter(text)
    if fm:
        try:
            meta = yaml.safe_load(fm) or {}
            if isinstance(meta, dict) and meta.get("abstract"):
                return re.sub(r"\s+", " ", str(meta["abstract"])).strip()
        except yaml.YAMLError:
            pass
    m = re.search(r"^abstract:\s*\|\s*\n((?:[ \t]+.*\n?)+)", text, flags=re.MULTILINE)
    if not m:
        return ""
    return re.sub(r"\s+", " ", re.sub(r"^[ \t]+", "", m.group(1), flags=re.MULTILINE)).strip()


def extract_abstract_words(text: str) -> int:
    abs_text = extract_abstract_text(text)
    return len(abs_text.split()) if abs_text else 0


def strip_markdown_prose(body: str) -> str:
    """Remove tables, fenced code, HTML comments, images, equations, and citekeys."""
    # Remove HTML comments
    s = re.sub(r"<!--.*?-->", " ", body, flags=re.DOTALL)
    # Remove fenced code blocks
    s = re.sub(r"```.*?```", " ", s, flags=re.DOTALL)
    # Remove display math
    s = re.sub(r"\$\$.*?\$\$", " ", s, flags=re.DOTALL)
    # Remove References section onward for prose rhetoric checks
    s = re.sub(r"\n#+\s*References\b.*$", "", s, flags=re.IGNORECASE | re.DOTALL)
    # Remove markdown image lines and links target URLs (keep visible alt/link text)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    # Remove table lines (rows starting with | or table captions starting with Table N:)
    lines = [
        ln for ln in s.splitlines()
        if not ln.lstrip().startswith("|")
        and not re.match(r"^\s*:\s*Table\s+\d+", ln)
        and not re.match(r"^\s*Table\s+\d+\.", ln)
    ]
    s = "\n".join(lines)
    # Remove Pandoc citation brackets & bare citekeys
    s = re.sub(r"\[[^\]]*@[A-Za-z0-9_:\-]+[^\]]*\]", " ", s)
    s = re.sub(r"@[A-Za-z0-9_:\-]+", " ", s)
    # Remove inline code and markdown formatting chars
    s = re.sub(r"`[^`]*`", " ", s)
    s = re.sub(r"^#+\s+.*$", " ", s, flags=re.MULTILINE)
    s = re.sub(r"[*_~>$\\{}]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def extract_citekeys(text: str) -> Set[str]:
    _, body = split_frontmatter(text)
    body = re.sub(r"```.*?```", " ", body, flags=re.DOTALL)
    body = re.sub(r"<!--.*?-->", " ", body, flags=re.DOTALL)
    body = re.sub(r"`[^`]*`", " ", body)
    # Match Pandoc @citekey (excluding email addresses)
    return {
        m.group(1)
        for m in re.finditer(r"(?<![A-Za-z0-9._%+-])@([A-Za-z][A-Za-z0-9_:\-]*[A-Za-z0-9])", body)
        if not m.group(1).startswith(("fig-", "tbl-", "eq-", "sec-"))
    }


def extract_bib_keys(bib_path: pathlib.Path) -> Set[str]:
    content = bib_path.read_text(encoding="utf-8")
    return set(re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,", content))


def scan_forbidden_domains(texts: List[str]) -> List[str]:
    raw = os.environ.get("AUDIT_FORBIDDEN_DOMAINS", "").strip()
    if not raw:
        return []
    domains = [d.strip().lower() for d in raw.split(",") if d.strip()]
    combined = "\n".join(texts).lower()
    return [d for d in domains if d in combined]


def audit_document(
    text: str,
    cover_text: str = "",
    bib_keys: Set[str] | None = None,
    lex: dict | None = None,
    min_abstract_words: int = 150,
    max_abstract_words: int = 250,
    allow_placeholders: bool = False,
) -> tuple[List[str], dict]:
    if lex is None:
        lex = load_lexicons()

    issues: List[str] = []
    fm, body = split_frontmatter(text)
    title = extract_title(fm)
    subtitle = extract_subtitle(fm)
    abs_text = extract_abstract_text(text)
    abs_words = len(abs_text.split()) if abs_text else 0
    prose = strip_markdown_prose(body)
    full_prose = (abs_text + " " + prose).strip()

    # 1. Single-part title check (no :, em-dash, en-dash, or spaced hyphen)
    two_part_pat = lex["structural_patterns"]["two_part_title"]
    has_colon_title = bool(re.search(two_part_pat, title)) if title else False
    if not title:
        issues.append("Missing title in YAML frontmatter.")
    elif has_colon_title:
        issues.append(f"Two-part title detected (forbidden colon/dash): '{title}'")
    if subtitle:
        issues.append(f"Subtitle field should be omitted in single-part title policy: '{subtitle}'")

    # 2. Abstract word count strictly 150-250
    if abs_words < min_abstract_words or abs_words > max_abstract_words:
        issues.append(
            f"Abstract word count ({abs_words}) outside allowed range [{min_abstract_words}, {max_abstract_words}]."
        )

    # 3. Forbidden domain & placeholder guards across manuscript + cover letter
    combined_all = [text] + ([cover_text] if cover_text else [])
    domain_hits = scan_forbidden_domains(combined_all)
    if domain_hits:
        issues.append(f"Forbidden domain leak(s): {domain_hits}")

    placeholder_hits: List[str] = []
    joined_all = "\n".join(combined_all)
    for pat in lex.get("placeholder_patterns", []):
        if re.search(pat, joined_all, flags=re.IGNORECASE):
            placeholder_hits.append(pat)
    if placeholder_hits and not allow_placeholders:
        issues.append(f"Unresolved placeholder pattern(s): {placeholder_hits}")

    # 4. Single-author voice: zero we/our/ours
    we_our_matches = re.findall(r"\b(?:we|our|ours)\b", full_prose, flags=re.IGNORECASE)
    if we_our_matches:
        issues.append(f"First-person plural pronoun(s) in single-author prose: {len(we_our_matches)} hit(s)")

    # 5. Gen-1 focal AI markers
    focal_hits: Dict[str, int] = {}
    for k, pat in lex.get("focal_ai_markers", {}).items():
        n = len(re.findall(pat, full_prose, flags=re.IGNORECASE))
        if n:
            focal_hits[k] = n
            issues.append(f"Gen-1 focal AI marker '{k}': {n} hit(s)")

    # 6. Cliché implication markers
    cliche_hits: Dict[str, int] = {}
    for k, pat in lex.get("cliche_implication_markers", {}).items():
        n = len(re.findall(pat, full_prose, flags=re.IGNORECASE))
        if n:
            cliche_hits[k] = n
            issues.append(f"Cliche implication marker '{k}': {n} hit(s)")

    # 7. Hidden AI syntactic tells (16 banned phrases)
    tell_hits: Dict[str, int] = {}
    for phrase in lex.get("banned_syntactic_tells", []):
        n = len(re.findall(rf"\b{re.escape(phrase)}\b", full_prose, flags=re.IGNORECASE))
        if n:
            tell_hits[phrase] = n
            issues.append(f"Banned syntactic tell '{phrase}': {n} hit(s)")

    # 8. Also check cover letter for focal AI, cliché, and banned tells (if provided)
    if cover_text:
        cover_clean = strip_markdown_prose(cover_text)
        for k, pat in lex.get("focal_ai_markers", {}).items():
            if re.search(pat, cover_clean, flags=re.IGNORECASE):
                issues.append(f"Cover letter contains Gen-1 focal AI marker '{k}'")
        for k, pat in lex.get("cliche_implication_markers", {}).items():
            if re.search(pat, cover_clean, flags=re.IGNORECASE):
                issues.append(f"Cover letter contains cliche implication marker '{k}'")
        for phrase in lex.get("banned_syntactic_tells", []):
            if re.search(rf"\b{re.escape(phrase)}\b", cover_clean, flags=re.IGNORECASE):
                issues.append(f"Cover letter contains banned syntactic tell '{phrase}'")

    # 9. Citation key coverage
    missing_cites: List[str] = []
    cited_keys = extract_citekeys(text)
    if bib_keys is not None:
        missing_cites = sorted(cited_keys - bib_keys)
        if missing_cites:
            issues.append(f"Missing citation key(s) in references.bib: {missing_cites}")

    # 10. Non-breaking human-style diagnostics (Geng & Trotta 2024/2025; formatting tells)
    n_is = len(re.findall(r"\bis\b", full_prose, flags=re.IGNORECASE))
    n_are = len(re.findall(r"\bare\b", full_prose, flags=re.IGNORECASE))
    secondary_hits: Dict[str, int] = {}
    for k, pat in lex.get("secondary_ai_markers", {}).items():
        n = len(re.findall(pat, full_prose, flags=re.IGNORECASE))
        if n:
            secondary_hits[k] = n

    body_pre_decl = re.split(r"\n#+\s*(?:Statements\s+and\s+Declarations|Declarations|References)\b", body, maxsplit=1, flags=re.IGNORECASE)[0]
    body_no_tables = "\n".join(ln for ln in body_pre_decl.splitlines() if not ln.lstrip().startswith("|"))
    body_no_code = re.sub(r"```.*?```", " ", body_no_tables, flags=re.DOTALL)
    prose_em_dashes = body_no_code.count("\u2014")
    bold_lead_in_lines = len(re.findall(r"(?m)^(?:\d+\.|-|\*)\s+\*\*[^*]+\*\*", body_no_code))
    inline_bold_phrases = len(re.findall(r"\*\*[^*]+\*\*", body_no_code))

    word_pat = lex["structural_patterns"]["word_token"]
    words = re.findall(word_pat, full_prose)
    copula_rate = (100.0 * (n_is + n_are) / len(words)) if words else 0.0
    sents = [s.strip() for s in re.split(r"[.!?]+", full_prose) if len(s.split()) >= 4]
    sent_lens = [len(s.split()) for s in sents]
    stats = {
        "title": title,
        "has_colon_title": has_colon_title,
        "abstract_words": abs_words,
        "domain_hits": domain_hits,
        "placeholder_hits": placeholder_hits,
        "we_our_hits": len(we_our_matches),
        "focal_hits": focal_hits,
        "cliche_hits": cliche_hits,
        "tell_hits": tell_hits,
        "secondary_hits": secondary_hits,
        "copula_count": n_is + n_are,
        "copula_per_100": copula_rate,
        "prose_em_dashes": prose_em_dashes,
        "bold_lead_in_lines": bold_lead_in_lines,
        "inline_bold_phrases": inline_bold_phrases,
        "cited_keys_count": len(cited_keys),
        "missing_citekeys": missing_cites,
        "total_prose_words": len(words),
        "sentence_count": len(sents),
        "sentence_len_mean": statistics.mean(sent_lens) if sent_lens else 0.0,
        "sentence_len_sd": statistics.stdev(sent_lens) if len(sent_lens) > 1 else 0.0,
    }
    return issues, stats


def audit_text(text: str, max_abstract_words: int = 250, min_abstract_words: int = 150) -> List[str]:
    """Backwards-compatible convenience wrapper for unit tests."""
    issues, _ = audit_document(
        text,
        min_abstract_words=min_abstract_words,
        max_abstract_words=max_abstract_words,
    )
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manuscript", type=pathlib.Path, default=REPO_ROOT / "manuscript/manuscript.qmd")
    parser.add_argument("--cover-letter", type=pathlib.Path, default=None)
    parser.add_argument("--bib", type=pathlib.Path, default=None)
    parser.add_argument("--lexicons", type=pathlib.Path, default=DEFAULT_LEXICONS)
    parser.add_argument("--min-abstract-words", type=int, default=150)
    parser.add_argument("--max-abstract-words", type=int, default=250)
    parser.add_argument("--allow-placeholders", action="store_true")
    args = parser.parse_args()

    if not args.manuscript.is_file():
        print(f"[ERROR] Manuscript not found: {args.manuscript}", file=sys.stderr)
        return 1

    text = args.manuscript.read_text(encoding="utf-8")
    cover_text = args.cover_letter.read_text(encoding="utf-8") if (args.cover_letter and args.cover_letter.is_file()) else ""
    bib_keys = extract_bib_keys(args.bib) if (args.bib and args.bib.is_file()) else None
    lex = load_lexicons(args.lexicons)

    issues, st = audit_document(
        text=text,
        cover_text=cover_text,
        bib_keys=bib_keys,
        lex=lex,
        min_abstract_words=args.min_abstract_words,
        max_abstract_words=args.max_abstract_words,
        allow_placeholders=args.allow_placeholders,
    )

    print("=== MANUSCRIPT v3 SELF-AUDIT REPORT (ai-rhetoric-vs-substance) ===")
    print(f"Title colon/dash: {st['has_colon_title']} (target: False)")
    print(f"Abstract word count: {st['abstract_words']} (limit: {args.min_abstract_words}-{args.max_abstract_words})")
    print(f"Forbidden domain hits: {st['domain_hits']} (target: [])")
    print(f"Unreplaced placeholders: {len(st['placeholder_hits'])} (target: 0)")
    print(f"First-person plural (we/our/ours): {st['we_our_hits']} (target: 0)")
    print(f"Gen-1 focal AI hits: {st['focal_hits']} (target: {{}})")
    print(f"Cliche implication hits: {st['cliche_hits']} (target: {{}})")
    print(f"Hidden AI syntactic tell hits: {st['tell_hits']} (target: {{}})")
    print(f"Gen-2/camouflage markers (diagnostic): {st['secondary_hits']}")
    print(f"Simple copula (is/are): {st['copula_count']} ({st['copula_per_100']:.2f} per 100 words; target >= 1.30)")
    print(f"Prose em-dashes: {st['prose_em_dashes']} | Bold lead-in items: {st['bold_lead_in_lines']} | Inline bold phrases: {st['inline_bold_phrases']}")
    if bib_keys is not None:
        print(f"Citations verified: {st['cited_keys_count'] - len(st['missing_citekeys'])}/{st['cited_keys_count']} (missing: {st['missing_citekeys']})")
    print(f"Total prose words: {st['total_prose_words']:,} | Sentences: {st['sentence_count']} | Sentence length: mean={st['sentence_len_mean']:.1f}, SD={st['sentence_len_sd']:.1f}")

    if issues:
        for item in issues:
            print(f"  [ISSUE] {item}")
        print("AUDIT STATUS: NEEDS REVISION")
        return 1

    print("AUDIT STATUS: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
