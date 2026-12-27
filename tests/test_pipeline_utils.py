"""Unit tests for pipeline scripts, audit tool, coding template, and Colab notebook."""

import csv
import importlib.util
import json
from pathlib import Path
import py_compile
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / rel_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestPipelineScaffold(unittest.TestCase):
    def test_scripts_compile(self) -> None:
        targets = [
            "src/01_fetch_macro_hours.py",
            "src/02_openalex_pilot.py",
            "src/03_full_search_and_dedup.py",
            "src/03b_prioritize_screening.py",
            "src/03c_screen_p1_high.py",
            "scripts/audit_manuscript.py",
        ]
        for rel in targets:
            with self.subTest(script=rel):
                py_compile.compile(str(REPO_ROOT / rel), doraise=True)

    def test_coding_sheet_template_columns(self) -> None:
        path = REPO_ROOT / "protocol/coding_sheet_template.csv"
        self.assertTrue(path.is_file())
        with path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            header = next(reader)
        required = {
            "study_id",
            "doi",
            "iso3_country_code",
            "data_collection_year",
            "selection_type",
            "schedule_type",
            "pay_maintained",
            "hours_cut_weekly",
            "follow_up_months",
            "outcome_domain",
            "outcome_source",
            "hedges_g",
        }
        missing = required - set(header)
        self.assertFalse(missing, f"Missing required coding columns: {missing}")

    def test_colab_notebook_structure_and_drive_sync(self) -> None:
        nb_path = REPO_ROOT / "notebooks/00_colab_setup_and_pilot.ipynb"
        self.assertTrue(nb_path.is_file())
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        self.assertEqual(nb.get("nbformat"), 4)
        joined = "\n".join(
            "".join(cell.get("source", [])) for cell in nb.get("cells", [])
        )
        self.assertIn("drive.mount", joined)
        self.assertIn("/content/drive/MyDrive", joined)
        self.assertIn("four-day-workweek-meta", joined)
        self.assertIn("clone", joined)
        self.assertIn("pull", joined)
        self.assertIn("01_fetch_macro_hours.py", joined)
        self.assertIn("02_openalex_pilot.py", joined)
        self.assertNotIn("return result", joined)

        nb1_path = REPO_ROOT / "notebooks/01_full_search_and_screening.ipynb"
        self.assertTrue(nb1_path.is_file())
        nb1 = json.loads(nb1_path.read_text(encoding="utf-8"))
        self.assertEqual(nb1.get("nbformat"), 4)
        joined1 = "\n".join(
            "".join(cell.get("source", [])) for cell in nb1.get("cells", [])
        )
        self.assertIn("drive.mount", joined1)
        self.assertIn("03_full_search_and_dedup.py", joined1)
        self.assertNotIn("return result", joined1)

        nb2_path = REPO_ROOT / "notebooks/02_screening_export_and_meta.ipynb"
        self.assertTrue(nb2_path.is_file())
        nb2 = json.loads(nb2_path.read_text(encoding="utf-8"))
        self.assertEqual(nb2.get("nbformat"), 4)
        joined2 = "\n".join(
            "".join(cell.get("source", [])) for cell in nb2.get("cells", [])
        )
        self.assertIn("drive.mount", joined2)
        self.assertIn("03b_prioritize_screening.py", joined2)
        self.assertIn("03c_screen_p1_high.py", joined2)
        self.assertIn("04_meta_analysis.R", joined2)
        self.assertNotIn("return result", joined2)
        self.assertTrue((REPO_ROOT / "src/04_meta_analysis.R").is_file())

    def test_audit_manuscript_logic(self) -> None:
        audit = _load_module("audit_manuscript", "scripts/audit_manuscript.py")
        clean_doc = (
            "---\n"
            "abstract: |\n"
            "  We synthesize empirical work-time reduction studies.\n"
            "---\n"
            "# Introduction\n"
            "Clear empirical prose.\n"
        )
        self.assertEqual(audit.audit_text(clean_doc, max_abstract_words=250), [])

        dirty_doc = (
            "---\n"
            "abstract: |\n"
            "  " + " ".join(["word"] * 260) + "\n"
            "---\n"
            "# Introduction\n"
            "TODO: fill in later.\n"
            "This study is a groundbreaking delve.\n"
        )
        issues = audit.audit_text(dirty_doc, max_abstract_words=250)
        self.assertTrue(any("TODO" in i for i in issues))
        self.assertTrue(any("groundbreaking" in i for i in issues))
        self.assertTrue(any("delve" in i for i in issues))
        self.assertTrue(any("exceeds limit" in i for i in issues))

    def test_p1_screening_decisions_and_application(self) -> None:
        mod = _load_module("screen_p1", "src/03c_screen_p1_high.py")
        decisions_path = REPO_ROOT / "config/p1_screening_decisions.yaml"
        self.assertTrue(decisions_path.is_file())
        decisions = mod.load_decisions(decisions_path)
        self.assertEqual(len(decisions), 40)
        n_inc = sum(1 for d in decisions.values() if d["screen_decision"] == "include")
        n_exc = sum(1 for d in decisions.values() if d["screen_decision"] == "exclude")
        self.assertEqual(n_inc, 8)
        self.assertEqual(n_exc, 32)

        synthetic_rows = [
            {
                "record_id": rec_id,
                "priority_tier": "P1_high",
                "priority_score": "10",
                "publication_year": "2025",
                "doi": "",
                "title": f"Title {rec_id}",
                "venue": "Venue",
                "screen_decision": "",
                "exclude_reason": "",
                "schedule_type_hint": "",
                "notes": "",
            }
            for rec_id in decisions
        ]
        synthetic_rows.append(
            {
                "record_id": "REC_99999",
                "priority_tier": "P2_medium",
                "priority_score": "7",
                "publication_year": "2024",
                "doi": "",
                "title": "Non-P1 row",
                "venue": "Venue",
                "screen_decision": "",
                "exclude_reason": "",
                "schedule_type_hint": "",
                "notes": "untouched",
            }
        )

        updated, log_rows = mod.apply_p1_decisions(synthetic_rows, decisions)
        self.assertEqual(len(updated), 41)
        self.assertEqual(len(log_rows), 40)
        p2_row = updated[-1]
        self.assertEqual(p2_row["record_id"], "REC_99999")
        self.assertEqual(p2_row["screen_decision"], "")
        self.assertEqual(p2_row["notes"], "untouched")
        self.assertEqual(updated[0]["screen_decision"], decisions[updated[0]["record_id"]]["screen_decision"])

        summary = mod.build_summary_rows(log_rows)
        self.assertEqual(summary[0]["screen_decision"], "include")
        self.assertEqual(summary[0]["count"], 8)
        self.assertEqual(sum(r["count"] for r in summary), 40)


if __name__ == "__main__":
    unittest.main()
