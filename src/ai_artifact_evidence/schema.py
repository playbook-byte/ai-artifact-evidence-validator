"""Versioned local artifact manifest; official attestations are separate adapters."""

import re
from copy import deepcopy
from dataclasses import dataclass

KINDS = frozenset({"dataset", "prompt", "model_config", "evaluation", "report"})
RELATIONS = frozenset({"uses", "derived_from", "evaluates"})


@dataclass(frozen=True)
class Artifact:
    """One content-addressed artifact with exactly one inline or file source."""

    id: str
    kind: str
    sha256: str
    bytes: int
    content: str | None
    path: str | None


@dataclass(frozen=True)
class Manifest:
    """Validated artifact specifications, lineage edges and bounded metadata."""

    artifacts: tuple[Artifact, ...]
    links: tuple[dict, ...]
    metadata: dict


def valid_id(value: object) -> bool:
    """Recognize stable bounded identifiers used by this local manifest profile."""
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value) is not None


def parse_manifest(payload: dict) -> Manifest:
    """Validate exact schema fields, source exclusivity and content-size claims."""
    if (
        set(payload) != {"schema_version", "artifacts", "links", "metadata"}
        or type(payload["schema_version"]) is not int
        or payload["schema_version"] != 2
    ):
        raise ValueError("unsupported manifest version")
    rows = payload["artifacts"]
    links = payload["links"]
    metadata = payload["metadata"]
    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= 128
        or not isinstance(links, list)
        or len(links) > 1024
    ):
        raise ValueError("artifact/lineage limits exceeded")
    if not isinstance(metadata, dict) or set(metadata) - {"producer", "purpose"}:
        raise ValueError("unsupported manifest metadata")
    if any(not isinstance(v, str) or len(v) > 128 for v in metadata.values()):
        raise ValueError("invalid manifest metadata")
    artifacts = []
    seen = set()
    for row in rows:
        required = {"id", "kind", "sha256", "bytes"}
        if (
            not isinstance(row, dict)
            or not required <= set(row)
            or set(row) - required not in ({"content"}, {"path"})
        ):
            raise ValueError("exactly one artifact content source required")
        if (
            not valid_id(row["id"])
            or row["id"] in seen
            or not isinstance(row["kind"], str)
            or row["kind"] not in KINDS
        ):
            raise ValueError("invalid, duplicate or unsupported artifact identity")
        if not isinstance(row["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]):
            raise ValueError("invalid artifact SHA-256")
        if type(row["bytes"]) is not int or not 0 <= row["bytes"] <= 65536:
            raise ValueError("invalid artifact byte length")
        source_key = "content" if "content" in row else "path"
        if not isinstance(row[source_key], str):
            raise ValueError("artifact source must be a string")
        seen.add(row["id"])
        artifacts.append(
            Artifact(
                row["id"],
                row["kind"],
                row["sha256"],
                row["bytes"],
                row.get("content"),
                row.get("path"),
            )
        )
    unique_links = set()
    for link in links:
        if not isinstance(link, dict) or set(link) != {"from", "to", "relation"}:
            raise ValueError("invalid lineage edge")
        if (
            not valid_id(link["from"])
            or not valid_id(link["to"])
            or not isinstance(link["relation"], str)
            or link["relation"] not in RELATIONS
        ):
            raise ValueError("invalid lineage endpoint or relation")
        key = (link["from"], link["to"], link["relation"])
        if key in unique_links:
            raise ValueError("duplicate lineage edge")
        unique_links.add(key)
    return Manifest(tuple(artifacts), tuple(deepcopy(links)), dict(metadata))
