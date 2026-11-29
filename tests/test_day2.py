"""Integrity, safe file access, graph cycles and canonicalization regressions."""

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ai_artifact_evidence.artifacts import read_artifact
from ai_artifact_evidence.core import evaluate

ROOT = Path(__file__).resolve().parents[1]


class DayTwoTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads((ROOT / "examples/day2.json").read_text())
        self.root = ROOT / "examples"

    def test_mixed_sources_and_no_signature_claim(self):
        report = evaluate(self.payload, root=self.root)
        self.assertTrue(report["passed"])
        self.assertEqual(report["artifacts"], 2)
        self.assertEqual(report["signature_verification"], "unsupported")
        self.assertNotIn("original synthetic", json.dumps(report))
        self.assertNotIn("artifacts/dataset.txt", json.dumps(report))

    def test_hash_and_length_mismatches_fail(self):
        for key, value in [("sha256", "0" * 64), ("bytes", 0)]:
            row = deepcopy(self.payload)
            row["artifacts"][0][key] = value
            self.assertFalse(evaluate(row, root=self.root)["passed"])

    def test_cycle_and_self_loop_fail(self):
        self.payload["links"].append({"from": "dataset", "to": "evaluation", "relation": "uses"})
        self.assertTrue(evaluate(self.payload, root=self.root)["cycle_detected"])
        self.payload["links"] = [{"from": "dataset", "to": "dataset", "relation": "uses"}]
        self.assertFalse(evaluate(self.payload, root=self.root)["passed"])

    def test_missing_endpoint_is_reported(self):
        self.payload["links"][0]["to"] = "missing"
        self.assertEqual(evaluate(self.payload, root=self.root)["broken_link_indexes"], [0])

    def test_duplicate_ids_edges_and_unknown_fields_rejected(self):
        for operation in [
            lambda p: p["artifacts"].append(deepcopy(p["artifacts"][0])),
            lambda p: p["links"].append(deepcopy(p["links"][0])),
            lambda p: p.update(signature="unsupported"),
        ]:
            row = deepcopy(self.payload)
            operation(row)
            with self.assertRaises(ValueError):
                evaluate(row, root=self.root)

    def test_both_content_sources_rejected(self):
        self.payload["artifacts"][0]["content"] = "ambiguous"
        with self.assertRaises(ValueError):
            evaluate(self.payload, root=self.root)

    def test_unknown_kind_boolean_version_and_boolean_size_rejected(self):
        for key, value in [("kind", "unknown"), ("bytes", True)]:
            row = deepcopy(self.payload)
            row["artifacts"][0][key] = value
            with self.assertRaises(ValueError):
                evaluate(row, root=self.root)
        self.payload["schema_version"] = True
        with self.assertRaises(ValueError):
            evaluate(self.payload, root=self.root)

    def test_reordered_artifacts_and_metadata_are_canonical(self):
        expected = evaluate(self.payload, root=self.root)["canonical_metadata_sha256"]
        self.payload["artifacts"].reverse()
        self.payload["metadata"] = {
            "purpose": self.payload["metadata"]["purpose"],
            "producer": self.payload["metadata"]["producer"],
        }
        self.assertEqual(
            evaluate(self.payload, root=self.root)["canonical_metadata_sha256"], expected
        )

    def test_traversal_and_absolute_paths_rejected(self):
        for path in ["../outside", "/etc/passwd", "a/../b", "a//b", "a/./b", "a\\b"]:
            with self.assertRaises(ValueError):
                read_artifact(self.root, path)

    def test_symlink_size_and_non_utf8_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "file").write_text("fixture")
            (root / "link").symlink_to(root / "file")
            (root / "large").write_bytes(b"x" * 65537)
            (root / "binary").write_bytes(b"\xff")
            for path in ["link", "large", "binary"]:
                with self.assertRaises((ValueError, OSError, UnicodeError)):
                    read_artifact(root, path)

    def test_inline_size_limit_rejected(self):
        self.payload["artifacts"][1]["content"] = "x" * 65537
        with self.assertRaises(ValueError):
            evaluate(self.payload, root=self.root)

    def test_file_mode_requires_selected_root(self):
        with self.assertRaises(ValueError):
            evaluate(self.payload)

    def test_inline_only_can_run_without_filesystem_access(self):
        self.payload["artifacts"] = [self.payload["artifacts"][1]]
        self.payload["links"] = []
        self.assertTrue(evaluate(self.payload)["passed"])
