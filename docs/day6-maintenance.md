# Bounded binary artifact integrity

Select `adapter_profile: "binary-artifact-manifest-v1"` with the existing schema-2 manifest fields. Run `python -m ai_artifact_evidence --input examples/day6.json`; the negative example exits 1. The original five-byte binary fixture is synthetic.

File-backed content is hashed as exact bytes without UTF-8 decoding. Inline JSON strings remain UTF-8. Existing unversioned, schema-2, in-toto and Croissant profiles retain their prior interpretation. Binary selection is explicit and included as `file_content_profile` in canonical metadata, so its canonical hash cannot be confused with the text profile.

Limits remain 64 KiB per file, 1 MiB aggregate and 128 artifacts. Root-confinement, descriptor no-follow traversal, rejection of symlinks/hardlinks/special files, exact byte lengths, lineage cycles and broken references are unchanged. This is intended for bounded evidence artifacts, not streaming multi-gigabyte model weights. Root and ancestors are trusted selections, not a hostile-process sandbox.

Hash or length disagreement is an evaluation failure (exit 1); unsafe paths, malformed manifests and unreadable/overlarge files exit 2. Reports contain IDs/hashes/lengths, not payload bytes. Signature verification remains unsupported.
