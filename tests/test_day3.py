"""Independent file-hash, reference, unsupported-claim and CLI output tests."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ai_artifact_evidence.core import evaluate

ROOT = Path(__file__).resolve().parents[1]


def fixture(kind):
    return json.loads((ROOT / "examples" / ("day3-" + kind + ".json")).read_text())


class ReferenceTests(unittest.TestCase):
    def test_both_profiles_independently_hash_actual_file(self):
        data = (ROOT / "examples/artifacts/dataset.txt").read_bytes()
        for kind in ["intoto", "croissant"]:
            r = evaluate(fixture(kind), root=ROOT / "examples")
            self.assertTrue(r["passed"])
            self.assertEqual(
                r["artifact_receipts"][0]["actual_sha256"], hashlib.sha256(data).hexdigest()
            )
            self.assertEqual(r["artifact_receipts"][0]["actual_bytes"], len(data))
            self.assertEqual(r["signature_verification"], "unsupported")

    def test_tampered_hash_fails(self):
        p = fixture("intoto")
        p["statement"]["subject"][0]["digest"]["sha256"] = "0" * 64
        self.assertFalse(evaluate(p, root=ROOT / "examples")["passed"])

    def test_croissant_length_and_hash_are_independent(self):
        p = fixture("croissant")
        p["dataset"]["distribution"][0]["contentSize"] = "0 B"
        r = evaluate(p, root=ROOT / "examples")
        self.assertFalse(r["passed"])
        self.assertTrue(r["artifact_receipts"][0]["digest_match"])

    def test_broken_reference_is_not_integrity_success(self):
        p = fixture("croissant")
        p["dataset"]["recordSet"][0]["field"][0]["source"]["fileObject"]["@id"] = "missing"
        r = evaluate(p, root=ROOT / "examples")
        self.assertFalse(r["passed"])
        self.assertFalse(r["references_valid"])

    def test_optional_statement_predicate_and_name(self):
        p = fixture("intoto")
        del p["statement"]["predicate"]
        del p["statement"]["subject"][0]["name"]
        self.assertTrue(evaluate(p, root=ROOT / "examples")["passed"])

    def test_unknown_algorithm_is_explicitly_unverified(self):
        p = fixture("intoto")
        p["statement"]["subject"][0]["digest"]["sha512"] = "a" * 128
        r = evaluate(p, root=ROOT / "examples")
        self.assertFalse(r["passed"])
        self.assertEqual(r["unsupported_fields"][0]["reason"], "unsupported_algorithm")

    def test_unknown_fields_are_masked_and_retained_by_source_hash(self):
        p = fixture("croissant")
        p["dataset"]["distribution"][0]["private-field"] = "hidden"
        r = evaluate(p, root=ROOT / "examples")
        self.assertFalse(r["passed"])
        self.assertNotIn("private-field", json.dumps(r))
        self.assertNotIn("hidden", json.dumps(r))

    def test_remote_context_is_never_fetched(self):
        p = fixture("croissant")
        p["dataset"]["@context"] = "https://example.invalid/context"
        with self.assertRaises(ValueError):
            evaluate(p, root=ROOT / "examples")

    def test_context_alias_override_rejected(self):
        p = fixture("croissant")
        p["dataset"]["@context"]["sha256"] = "https://example.invalid/fake"
        with self.assertRaises(ValueError):
            evaluate(p, root=ROOT / "examples")

    def test_remote_content_url_uses_only_explicit_local_binding(self):
        p = fixture("croissant")
        p["dataset"]["distribution"][0]["contentUrl"] = "https://example.invalid/never-fetch"
        r = evaluate(p, root=ROOT / "examples")
        self.assertTrue(r["passed"])
        self.assertEqual(r["network_requests"], 0)

    def test_duplicate_or_missing_bindings_rejected(self):
        for bindings in [
            [],
            [{"subject_index": True, "path": "artifacts/dataset.txt"}],
            [{"subject_index": 9, "path": "artifacts/dataset.txt"}],
        ]:
            p = fixture("intoto")
            p["bindings"] = bindings
            with self.assertRaises(ValueError):
                evaluate(p, root=ROOT / "examples")

    def test_duplicate_file_and_field_ids_rejected(self):
        p = fixture("croissant")
        p["dataset"]["distribution"].append(deepcopy(p["dataset"]["distribution"][0]))
        with self.assertRaises(ValueError):
            evaluate(p, root=ROOT / "examples")
        p = fixture("croissant")
        p["dataset"]["recordSet"][0]["field"][0]["@id"] = "dataset-file"
        with self.assertRaises(ValueError):
            evaluate(p, root=ROOT / "examples")

    def test_binding_traversal_rejected(self):
        p = fixture("intoto")
        p["bindings"][0]["path"] = "../outside"
        with self.assertRaises(ValueError):
            evaluate(p, root=ROOT / "examples")

    def test_source_file_tamper_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "artifacts").mkdir()
            (root / "artifacts/dataset.txt").write_text("changed")
            self.assertFalse(evaluate(fixture("croissant"), root=root)["passed"])

    def test_wrong_schema_and_nonfinite_predicate_rejected(self):
        p = fixture("intoto")
        p["statement"]["_type"] = "https://in-toto.io/Statement/v0.1"
        with self.assertRaises(ValueError):
            evaluate(p, root=ROOT / "examples")
        p = fixture("intoto")
        p["statement"]["predicate"]["x"] = float("inf")
        with self.assertRaises(ValueError):
            evaluate(p, root=ROOT / "examples")

    def test_cli_cannot_overwrite_bound_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.txt"
            source.write_text("preserve-source")
            p = fixture("intoto")
            p["bindings"][0]["path"] = "source.txt"
            input_file = root / "input.json"
            input_file.write_text(json.dumps(p))
            env = os.environ.copy()
            env["PYTHONPATH"] = str(ROOT / "src")
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "ai_artifact_evidence",
                    "--input",
                    str(input_file),
                    "--output",
                    str(source),
                ],
                env=env,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(source.read_text(), "preserve-source")
