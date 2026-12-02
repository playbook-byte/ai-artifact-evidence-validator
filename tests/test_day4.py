"""Fifty bundles, exact failure categories and real filesystem boundary probes."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ai_artifact_evidence.artifacts import read_artifact
from ai_artifact_evidence.core import evaluate

ROOT = Path(__file__).resolve().parents[1]


class DayFourTests(unittest.TestCase):
    def setUp(self):
        self.p = json.loads((ROOT / "examples/day4.json").read_text())

    def test_fifty_unique_bundles_and_explicit_partitions(self):
        cases = self.p["cases"]
        self.assertEqual(len(cases), 50)
        self.assertEqual(len({json.dumps(c["input"], sort_keys=True) for c in cases}), 50)
        r = evaluate(self.p, root=ROOT / "examples")
        self.assertTrue(r["passed"], [x for x in r["results"] if not x["matched"]])
        self.assertEqual(r["expected_status_counts"], {"pass": 10, "fail": 15, "invalid": 25})

    def test_failure_categories_and_no_signature_verification(self):
        r = evaluate(self.p, root=ROOT / "examples")
        for category in [
            "digest_mismatch",
            "length_mismatch",
            "lineage_cycle",
            "broken_reference",
            "unsupported_claim_or_field",
        ]:
            self.assertGreater(r["completed_failure_categories"][category], 0)
        self.assertGreater(r["validation_error_categories"]["filesystem_boundary"], 0)
        self.assertTrue(
            all(x["signature_verification"] == "unsupported" for x in r["verification_receipts"])
        )

    def test_unsupported_signature_is_not_silently_accepted(self):
        for case in self.p["cases"]:
            if "signature" in case["category"]:
                r = evaluate(case["input"], root=ROOT / "examples")
                self.assertFalse(r["passed"])
                self.assertEqual(r["signature_verification"], "unsupported")

    def test_aggregate_omits_sensitive_unknown_values(self):
        self.assertNotIn(
            "SYNTHETIC_ARTIFACT_PRIVATE", json.dumps(evaluate(self.p, root=ROOT / "examples"))
        )

    def test_actual_symlink_and_hardlink_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "source").write_text("synthetic")
            (root / "link").symlink_to(root / "source")
            with self.assertRaises((ValueError, OSError)):
                read_artifact(root, "link")
            os.link(root / "source", root / "hardlink")
            with self.assertRaises((ValueError, OSError)):
                read_artifact(root, "hardlink")

    def test_corpus_cli_protects_nested_bound_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "keep.txt"
            source.write_text("keep")
            self.p["cases"] = self.p["cases"][5:6]
            self.p["cases"][0]["input"]["bindings"][0]["path"] = "keep.txt"
            manifest = root / "corpus.json"
            manifest.write_text(json.dumps(self.p))
            env = os.environ.copy()
            env["PYTHONPATH"] = str(ROOT / "src")
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "ai_artifact_evidence",
                    "--input",
                    str(manifest),
                    "--output",
                    str(source),
                ],
                env=env,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(source.read_text(), "keep")

    def test_expected_error_category_mismatch_fails(self):
        case = next(c for c in self.p["cases"] if c["category"] == "path_traversal")
        case["expected_error"] = "missing_file"
        self.assertFalse(evaluate(self.p, root=ROOT / "examples")["passed"])
