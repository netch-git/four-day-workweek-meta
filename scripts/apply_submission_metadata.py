#!/usr/bin/env python3
"""apply_submission_metadata.py

Switch manuscript YAML frontmatter and data/code repository disclosure cleanly
between double-anonymous peer-review mode and named preprint mode.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

PREPRINT_AUTHOR_BLOCK = """author:
  - name: "Koichi Yamane"
    affiliation: "Independent Researcher, Japan"
    orcid: "0009-0007-8227-5727" """.rstrip()

ANONYMOUS_AUTHOR_BLOCK = """author:
  - name: "Anonymized for Peer Review"
    affiliation: "Withheld for Double-Anonymous Review" """.rstrip()

REPO_URL = "https://github.com/netch-git/four-day-workweek-meta"
ANON_REPO_TEXT = "the anonymous supplementary archive provided for peer review (public repository URL withheld during double-anonymous review)"
PREPRINT_REPO_TEXT = f"the public replication repository ({REPO_URL})"


def apply_mode(text: str, mode: str) -> str:
    if mode not in {"anonymous", "preprint"}:
        raise ValueError(f"Unsupported mode: {mode}")

    # Replace author block in YAML frontmatter
    m = re.match(r"^(---\s*\n)(.*?)(\n---\s*\n)", text, flags=re.DOTALL)
    if not m:
        raise ValueError("YAML frontmatter not found in manuscript.")
    fm = m.group(2)
    target_block = ANONYMOUS_AUTHOR_BLOCK if mode == "anonymous" else PREPRINT_AUTHOR_BLOCK
    if re.search(r"^author:\s*\n(?:[ \t]+.*\n?)+", fm, flags=re.MULTILINE):
        fm = re.sub(
            r"^author:\s*\n(?:[ \t]+.*\n?)+",
            target_block + "\n",
            fm,
            count=1,
            flags=re.MULTILINE,
        )
    else:
        fm = fm.rstrip() + "\n" + target_block + "\n"
    out = m.group(1) + fm.rstrip() + "\n" + m.group(3) + text[m.end() :]

    # Toggle repository URL / author identity in body declarations
    if mode == "preprint":
        out = out.replace(ANON_REPO_TEXT, PREPRINT_REPO_TEXT)
        out = out.replace(
            "Author name, affiliation, and ORCID are withheld for double-anonymous peer review.",
            "Author: Koichi Yamane (Independent Researcher, Japan; ORCID: 0009-0007-8227-5727).",
        )
    else:
        out = out.replace(PREPRINT_REPO_TEXT, ANON_REPO_TEXT)
        out = out.replace(
            "Author: Koichi Yamane (Independent Researcher, Japan; ORCID: 0009-0007-8227-5727).",
            "Author name, affiliation, and ORCID are withheld for double-anonymous peer review.",
        )
        out = out.replace("Koichi Yamane", "Anonymized Author")
        out = out.replace("0009-0007-8227-5727", "")
        out = out.replace(REPO_URL, "[withheld for anonymous review]")

    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    parser.add_argument("--mode", choices=["anonymous", "preprint"], required=True)
    args = parser.parse_args()

    if not args.input.is_file():
        print(f"[ERROR] Input not found: {args.input}", file=sys.stderr)
        return 1

    transformed = apply_mode(args.input.read_text(encoding="utf-8"), args.mode)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(transformed, encoding="utf-8")
    print(f"[DONE] Wrote {args.output} in '{args.mode}' mode.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
