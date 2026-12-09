"""Binary content is explicit; previous UTF-8 and root-confinement rules persist."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from ai_artifact_evidence.core import evaluate

ROOT = Path(__file__).resolve().parents[1]


class BinaryTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads((ROOT / "examples/day6.json").read_text())

    def test_arbitrary_bytes_verified_without_decoding(self):
        report = evaluate(self.payload, root=ROOT / "examples")
        self.assertTrue(report["passed"])
        self.assertEqual(report["total_bytes"], 5)
        self.assertEqual(
            report["canonical_metadata"]["file_content_profile"], "bounded-arbitrary-bytes-v1"
        )
        self.assertEqual(report["signature_verification"], "unsupported")

    def test_old_profile_still_requires_utf8(self):
        del self.payload["adapter_profile"]
        with self.assertRaises(UnicodeError):
            evaluate(self.payload, root=ROOT / "examples")

    def test_hash_and_length_fail_independently(self):
        self.payload["artifacts"][0]["sha256"] = "0" * 64
        self.payload["artifacts"][0]["bytes"] = 0
        report = evaluate(self.payload, root=ROOT / "examples")
        self.assertFalse(report["passed"])
        self.assertEqual(report["hash_mismatch_ids"], ["synthetic_binary"])
        self.assertEqual(report["length_mismatch_ids"], ["synthetic_binary"])

    def test_canonical_hash_binds_content_profile(self):
        self.payload["artifacts"][0] = {
            "id": "text",
            "kind": "prompt",
            "content": "hello",
            "bytes": 5,
            "sha256": hashlib.sha256(b"hello").hexdigest(),
        }
        binary = evaluate(self.payload)
        del self.payload["adapter_profile"]
        text = evaluate(self.payload)
        self.assertNotEqual(binary["canonical_metadata_sha256"], text["canonical_metadata_sha256"])

    def test_exact_boundary_and_overflow(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "binary.bin"
            content = b"\xff" * 65536
            path.write_bytes(content)
            self.payload["artifacts"][0].update(
                path="binary.bin", bytes=len(content), sha256=hashlib.sha256(content).hexdigest()
            )
            self.assertTrue(evaluate(self.payload, root=Path(temp))["passed"])
            path.write_bytes(content + b"x")
            with self.assertRaises(ValueError):
                evaluate(self.payload, root=Path(temp))

    def test_traversal_and_link_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "linked").symlink_to(ROOT / "examples/binary-synthetic.bin")
            for path in ("../binary-synthetic.bin", "linked"):
                self.payload["artifacts"][0]["path"] = path
                with self.assertRaises((ValueError, OSError)):
                    evaluate(self.payload, root=root)

    def test_missing_root_rejected(self):
        with self.assertRaises(ValueError):
            evaluate(self.payload)

    def test_cycle_and_inline_validation_remain(self):
        self.payload["links"] = [
            {"from": "synthetic_binary", "to": "synthetic_binary", "relation": "uses"}
        ]
        self.assertFalse(evaluate(self.payload, root=ROOT / "examples")["passed"])
