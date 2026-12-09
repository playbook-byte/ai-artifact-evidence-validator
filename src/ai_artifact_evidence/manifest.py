"""Filesystem/inline content integrity with deterministic canonical metadata."""

import hashlib
import json
from pathlib import Path

from .artifacts import read_artifact
from .lineage import validate_lineage
from .schema import parse_manifest


def canonical_hash(value: object) -> str:
    """Hash compact sorted-key finite UTF-8 JSON, independent of host paths."""
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
    ).hexdigest()


def evaluate_manifest(payload: dict, root: Path | None, *, binary_files: bool = False) -> dict:
    """Check exact byte claims and directed lineage without asserting signer trust."""
    manifest = parse_manifest(payload)
    receipts = []
    mismatches = []
    length_mismatches = []
    canonical = []
    total = 0
    for artifact in sorted(manifest.artifacts, key=lambda item: item.id):
        if artifact.path is not None:
            if root is None:
                raise ValueError("file artifacts require a selected root")
            data = read_artifact(root, artifact.path, require_utf8=not binary_files)
        else:
            data = artifact.content.encode("utf-8")
            if len(data) > 65536:
                raise ValueError("inline content limit exceeded")
        total += len(data)
        if total > 1024 * 1024:
            raise ValueError("total artifact content limit exceeded")
        actual = hashlib.sha256(data).hexdigest()
        if actual != artifact.sha256:
            mismatches.append(artifact.id)
        if len(data) != artifact.bytes:
            length_mismatches.append(artifact.id)
        receipts.append(
            {"id": artifact.id, "kind": artifact.kind, "sha256": actual, "bytes": len(data)}
        )
        # Canonical metadata records declarations, not paths or payload values.
        canonical.append(
            {
                "id": artifact.id,
                "kind": artifact.kind,
                "sha256": artifact.sha256,
                "bytes": artifact.bytes,
            }
        )
    graph = validate_lineage({item.id for item in manifest.artifacts}, manifest.links)
    sorted_links = sorted(manifest.links, key=lambda row: (row["from"], row["to"], row["relation"]))
    metadata = {
        "schema_version": 2,
        "artifacts": canonical,
        "links": sorted_links,
        "metadata_sha256": canonical_hash(manifest.metadata),
    }
    if binary_files:
        metadata["file_content_profile"] = "bounded-arbitrary-bytes-v1"
    return dict(
        graph,
        profile="binary-artifact-manifest-v1" if binary_files else "artifact-manifest-v2",
        passed=not (
            mismatches
            or length_mismatches
            or graph["broken_link_indexes"]
            or graph["cycle_detected"]
        ),
        artifacts=len(receipts),
        hash_mismatch_ids=mismatches,
        length_mismatch_ids=length_mismatches,
        artifact_receipts=receipts,
        total_bytes=total,
        canonical_metadata=metadata,
        canonical_metadata_sha256=canonical_hash(metadata),
        signature_verification="unsupported",
    )
