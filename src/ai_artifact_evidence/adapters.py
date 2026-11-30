"""Offline in-toto Statement v1 and Croissant 1.0 file-reference subsets.

Integrity is checked against independently opened local files. No URI, predicate,
JSON-LD context, signature or executable material is fetched or evaluated.
"""

import hashlib
import math
import re
from urllib.parse import urlsplit

from .artifacts import read_artifact
from .manifest import canonical_hash

STATEMENT = "https://in-toto.io/Statement/v1"
CROISSANT = "http://mlcommons.org/croissant/1.0"
CONTEXT = {
    "@vocab": "https://schema.org/",
    "cr": "http://mlcommons.org/croissant/",
    "conformsTo": "http://purl.org/dc/terms/conformsTo",
}
PROFILES = {"in-toto-statement-v1-local-sha256-v1", "croissant-1.0-file-references-v1"}


def bound(value, depth=0, budget=None):
    """Bound direct-call JSON including opaque predicate and extension material."""
    if budget is None:
        budget = [0]
    budget[0] += 1
    if depth > 32 or budget[0] > 30000:
        raise ValueError("reference structural bound exceeded")
    if isinstance(value, dict):
        if any(not isinstance(k, str) for k in value):
            raise ValueError("JSON keys required")
        for v in value.values():
            bound(v, depth + 1, budget)
    elif isinstance(value, list):
        for v in value:
            bound(v, depth + 1, budget)
    elif (
        type(value) not in (str, int, float, bool, type(None))
        or type(value) is float
        and not math.isfinite(value)
    ):
        raise ValueError("finite reference JSON required")


def fields(row, required, allowed, path, unsupported):
    """Require interpreted fields and report all unhandled fields as ordinal paths."""
    if not isinstance(row, dict) or not set(required) <= set(row):
        raise ValueError("missing reference fields")
    for i, _ in enumerate(sorted(set(row) - set(allowed))):
        unsupported.append({"path": path, "source_field_index": i, "reason": "unsupported_field"})


def text(value, maximum=1024):
    """Validate bounded identifiers/text without treating them as file paths."""
    if not isinstance(value, str) or not 1 <= len(value) <= maximum:
        raise ValueError("bounded text required")
    return value


def sha256(value):
    """Validate an exact lowercase SHA-256 declaration."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("invalid SHA-256 declaration")
    return value


def bindings(rows, identities, key):
    """Require exactly one caller-selected file for every declared artifact."""
    if not isinstance(rows, list) or len(rows) != len(identities) or not 1 <= len(rows) <= 128:
        raise ValueError("complete bounded local bindings required")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {key, "path"}:
            raise ValueError("invalid local binding")
        identity = row[key]
        if (
            type(identity) is not (int if key == "subject_index" else str)
            or identity not in identities
            or identity in result
            or not isinstance(row["path"], str)
        ):
            raise ValueError("duplicate or unknown local binding")
        result[identity] = row["path"]
    return result


def read_receipts(specs, paths, root):
    """Hash actual bounded root-confined file bytes and compare declarations."""
    if root is None:
        raise ValueError("a selected artifact root is required")
    receipts = []
    total = 0
    for identity, declared, length in specs:
        data = read_artifact(root, paths[identity])
        total += len(data)
        if total > 1024 * 1024:
            raise ValueError("total artifact byte bound exceeded")
        actual = hashlib.sha256(data).hexdigest()
        receipts.append(
            {
                "source_index": len(receipts),
                "actual_sha256": actual,
                "actual_bytes": len(data),
                "digest_match": declared is not None and actual == declared,
                "length_match": None if length is None else length == len(data),
            }
        )
    return receipts


def statement(payload, root):
    """Validate Statement-v1 envelope and local subject hashes, not signer trust."""
    required = {"schema_version", "adapter_profile", "statement", "bindings"}
    if set(payload) != required:
        raise ValueError("unsupported statement envelope")
    doc = payload["statement"]
    unsupported = []
    fields(
        doc,
        {"_type", "subject", "predicateType"},
        {"_type", "subject", "predicateType", "predicate"},
        "/statement",
        unsupported,
    )
    if doc["_type"] != STATEMENT:
        raise ValueError("Statement v1 required")
    uri = urlsplit(text(doc["predicateType"]))
    if uri.scheme not in {"http", "https"} or not uri.netloc or uri.username or uri.password:
        raise ValueError("absolute predicate type URI required by local subset")
    if not isinstance(doc.get("predicate", {}), dict):
        raise ValueError("predicate object required")
    subjects = doc["subject"]
    if not isinstance(subjects, list) or not 1 <= len(subjects) <= 128:
        raise ValueError("bounded nonempty subjects required")
    specs = []
    for i, row in enumerate(subjects):
        fields(row, {"digest"}, {"name", "digest"}, f"/statement/subject/{i}", unsupported)
        if "name" in row:
            text(row["name"])
        digests = row["digest"]
        if not isinstance(digests, dict) or not digests:
            raise ValueError("digest map required")
        for algorithm, value in digests.items():
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{1,256}", value):
                raise ValueError("hex digest required")
            if algorithm != "sha256":
                unsupported.append(
                    {"path": f"/statement/subject/{i}/digest", "reason": "unsupported_algorithm"}
                )
        digest = sha256(digests["sha256"]) if "sha256" in digests else None
        specs.append((i, digest, None))
    paths = bindings(payload["bindings"], set(range(len(subjects))), "subject_index")
    receipts = read_receipts(specs, paths, root)
    return {
        "source_sha256": canonical_hash(doc),
        "unsupported_fields": unsupported,
        "artifact_receipts": receipts,
        "references_valid": True,
        "predicate_sha256": canonical_hash(doc.get("predicate", {})),
        "predicate_validation": "opaque-not-verified",
        "signature_verification": "unsupported",
        "verified_fields": ["statement_type", "subject_sha256_against_local_bytes"],
        "unverified_fields": ["predicate_claims", "signer_identity", "signature", "producer_trust"],
    }


def croissant(payload, root):
    """Resolve pinned local FileObject references and verify hashes/content sizes."""
    if set(payload) != {"schema_version", "adapter_profile", "dataset", "bindings"}:
        raise ValueError("unsupported Croissant envelope")
    doc = payload["dataset"]
    unsupported = []
    fields(
        doc,
        {"@context", "@type", "conformsTo", "name", "distribution"},
        {
            "@context",
            "@type",
            "conformsTo",
            "name",
            "description",
            "license",
            "distribution",
            "recordSet",
        },
        "/dataset",
        unsupported,
    )
    if doc["@context"] != CONTEXT or doc["@type"] != "Dataset" or doc["conformsTo"] != CROISSANT:
        raise ValueError("pinned Croissant context and version required")
    text(doc["name"])
    for key in ("description", "license"):
        if key in doc:
            text(doc[key], 8192)
    distribution = doc["distribution"]
    if not isinstance(distribution, list) or not 1 <= len(distribution) <= 128:
        raise ValueError("bounded distributions required")
    ids = set()
    specs = []
    for i, row in enumerate(distribution):
        fields(
            row,
            {"@type", "@id", "contentUrl", "sha256", "contentSize"},
            {
                "@type",
                "@id",
                "name",
                "description",
                "contentUrl",
                "sha256",
                "contentSize",
                "encodingFormat",
            },
            f"/dataset/distribution/{i}",
            unsupported,
        )
        identity = text(row["@id"], 256)
        if row["@type"] != "cr:FileObject" or identity in ids:
            raise ValueError("unique FileObject identities required")
        text(row["contentUrl"])
        for key in ("name", "description", "encodingFormat"):
            if key in row:
                text(row[key], 8192)
        size = (
            re.fullmatch(r"(0|[1-9][0-9]{0,5}) B", row["contentSize"])
            if isinstance(row["contentSize"], str)
            else None
        )
        if size is None or int(size[1]) > 65536:
            raise ValueError("bounded byte contentSize required")
        ids.add(identity)
        specs.append((identity, sha256(row["sha256"]), int(size[1])))
    paths = bindings(payload["bindings"], ids, "file_object_id")
    references = []
    seen = set(ids)
    sets = doc.get("recordSet", [])
    if not isinstance(sets, list) or len(sets) > 128:
        raise ValueError("bounded RecordSets required")
    for ri, record in enumerate(sets):
        fields(
            record,
            {"@type", "@id", "field"},
            {"@type", "@id", "name", "description", "field"},
            f"/dataset/recordSet/{ri}",
            unsupported,
        )
        identity = text(record["@id"], 256)
        if record["@type"] != "cr:RecordSet" or identity in seen:
            raise ValueError("unique RecordSet ID required")
        seen.add(identity)
        for key in ("name", "description"):
            if key in record:
                text(record[key], 8192)
        rows = record["field"]
        if not isinstance(rows, list) or not 1 <= len(rows) <= 256:
            raise ValueError("bounded Fields required")
        for fi, field in enumerate(rows):
            path = f"/dataset/recordSet/{ri}/field/{fi}"
            fields(
                field,
                {"@type", "@id", "dataType", "source"},
                {"@type", "@id", "name", "description", "dataType", "source"},
                path,
                unsupported,
            )
            identity = text(field["@id"], 256)
            if field["@type"] != "cr:Field" or identity in seen:
                raise ValueError("unique Field ID required")
            seen.add(identity)
            for key in ("name", "description"):
                if key in field:
                    text(field[key], 8192)
            text(field["dataType"])
            source = field["source"]
            fields(
                source,
                {"fileObject", "extract"},
                {"fileObject", "extract"},
                path + "/source",
                unsupported,
            )
            fields(source["fileObject"], {"@id"}, {"@id"}, path + "/source/fileObject", unsupported)
            target = text(source["fileObject"]["@id"], 256)
            fields(source["extract"], {"column"}, {"column"}, path + "/source/extract", unsupported)
            text(source["extract"]["column"], 256)
            references.append({"recordset_index": ri, "field_index": fi, "resolved": target in ids})
    receipts = read_receipts(specs, paths, root)
    return {
        "source_sha256": canonical_hash(doc),
        "unsupported_fields": unsupported,
        "artifact_receipts": receipts,
        "references_valid": all(r["resolved"] for r in references),
        "reference_receipts": references,
        "signature_verification": "unsupported",
        "jsonld_processing": "fixed-local-context-only",
        "verified_fields": [
            "conformsTo",
            "fixed_context",
            "FileObject_sha256_against_local_bytes",
            "contentSize",
            "Field_source_FileObject_reference",
        ],
        "unverified_fields": [
            "record_values",
            "column_existence",
            "license_rights",
            "remote_content",
            "full_JSON-LD_semantics",
        ],
    }


def evaluate_reference(payload, root):
    """Dispatch strict pinned subsets and keep unsupported claims visible."""
    if (
        type(payload.get("schema_version")) is not int
        or payload["schema_version"] != 2
        or payload.get("adapter_profile") not in PROFILES
    ):
        raise ValueError("unsupported reference adapter")
    bound(payload)
    result = (statement if payload["adapter_profile"].startswith("in-toto") else croissant)(
        payload, root
    )
    result.update(
        profile="artifact-reference-integrity-v1",
        adapter_profile=payload["adapter_profile"],
        network_requests=0,
    )
    result["passed"] = (
        not result["unsupported_fields"]
        and result["references_valid"]
        and all(
            r["digest_match"] and r["length_match"] is not False
            for r in result["artifact_receipts"]
        )
    )
    return result
