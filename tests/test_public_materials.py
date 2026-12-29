"""Public examples, release archives and local documentation form a single kit."""

import csv
from pathlib import Path
import re
import unittest

import pymupdf

ROOT = Path(__file__).resolve().parents[1]


class PublicMaterialsTests(unittest.TestCase):
    def test_example_terms_match_the_page_used_in_the_quickstart(self):
        assets = ROOT / "docs/assets"
        with (assets / "field-terms.csv").open(encoding="utf-8", newline="") as stream:
            terms = list(csv.DictReader(stream))
        self.assertEqual(len(terms), 3)
        with pymupdf.open(assets / "field-notes.pdf") as pdf:
            self.assertEqual(pdf.page_count, 2)
            self.assertEqual(pdf.embfile_count(), 0)
            page = str(pdf[1].get_text())
            self.assertIn("47 cm", page)
            for term in terms:
                self.assertEqual(term["tgt_lng"], "zh")
                self.assertTrue(term["target"])
                self.assertIn(term["source"], page)

    def test_entry_points_link_to_existing_examples_and_guides(self):
        for filename in ("README.md", "README.en.md"):
            data = (ROOT / filename).read_text(encoding="utf-8")
            for name in (
                "field-notes.pdf",
                "field-terms.csv",
                "THIRD_PARTY_NOTICES.md",
            ):
                self.assertIn(name, data)
            for match in re.finditer(
                r'\]\(([^)]+)\)|(?:src|href|srcset)="([^"]+)"', data
            ):
                ref = match[1] or match[2]
                if not ref.startswith(("https://", "#")):
                    self.assertTrue((ROOT / ref.partition("#")[0]).is_file(), ref)

    def test_release_includes_third_party_notices_and_rejects_clobbering(self):
        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertNotIn("--clobber", workflow)
        self.assertIn("scripts/collect_licenses.py", workflow)
        self.assertGreaterEqual(workflow.count("THIRD_PARTY_NOTICES.md"), 3)
        self.assertIn("--notes-file", workflow)
