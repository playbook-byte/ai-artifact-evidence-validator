"""Check inline UTF-8 artifact hashes and declared lineage references."""

import hashlib
import re


def evaluate_legacy(payload):
    """Preserve the original inline artifact and endpoint-only profile."""
    artifacts = payload.get("artifacts")
    links = payload.get("links")
    if not isinstance(artifacts, list) or not artifacts or not isinstance(links, list):
        raise ValueError("nonempty artifacts and a links list are required")
    ids = set()
    mismatches = []
    for artifact in artifacts:
        if not isinstance(artifact, dict):
            raise ValueError("each artifact must be an object")
        identity = artifact.get("id")
        content = artifact.get("content")
        digest = artifact.get("sha256")
        if not isinstance(identity, str) or not identity or identity in ids:
            raise ValueError("artifact IDs must be nonempty and unique")
        if not isinstance(content, str) or not isinstance(digest, str):
            raise ValueError("content and sha256 must be strings")
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("sha256 must contain 64 lowercase hexadecimal characters")
        ids.add(identity)
        if hashlib.sha256(content.encode("utf-8")).hexdigest() != digest:
            mismatches.append(identity)
    broken = []
    for index, link in enumerate(links):
        if (
            not isinstance(link, dict)
            or not isinstance(link.get("from"), str)
            or not isinstance(link.get("to"), str)
        ):
            raise ValueError("each link requires string from and to identifiers")
        if link["from"] not in ids or link["to"] not in ids:
            broken.append(index)
    return {
        "profile": "inline-artifact-lineage-v1",
        "passed": not mismatches and not broken,
        "artifacts": len(artifacts),
        "hash_mismatch_ids": mismatches,
        "broken_link_indexes": broken,
        "signature_verification": "pending",
    }


def evaluate(payload: dict, *, root=None) -> dict:
    """Dispatch explicit local manifests while retaining unversioned fixtures."""
    if "corpus_profile" in payload:
        from .corpus import evaluate_corpus

        return evaluate_corpus(payload, lambda value: evaluate(value, root=root))
    if payload.get("adapter_profile") == "binary-artifact-manifest-v1":
        from .manifest import evaluate_manifest

        request = {key: value for key, value in payload.items() if key != "adapter_profile"}
        return evaluate_manifest(request, root, binary_files=True)
    if "adapter_profile" in payload:
        from .adapters import evaluate_reference

        return evaluate_reference(payload, root)
    if "schema_version" in payload:
        from .manifest import evaluate_manifest

        return evaluate_manifest(payload, root)
    return evaluate_legacy(payload)
