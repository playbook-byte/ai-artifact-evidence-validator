# Day 3 statement and dataset-reference integrity

Two pinned subsets validate actual caller-selected local files. Fixtures are original synthetic content. Upstream schema versions, reviewed revisions and source URLs are recorded in examples/adapter-source-pins.json. Both adapters retain source identity via canonical source SHA-256 and report unhandled fields using masked ordinal positions; source documents remain authoritative for unrepresented content.

## in-toto Statement v1

Selector: `in-toto-statement-v1-local-sha256-v1`. `_type` is exactly https://in-toto.io/Statement/v1. Subjects carry digest maps; SHA-256 is independently computed from local bytes. Subject names and predicate are optional. Bindings identify subject positions rather than infer filesystem paths from names. This does not assert that names determine subject identity. [Reviewed upstream Statement specification](https://github.com/in-toto/attestation/blob/50bf01716982189898823e90586075f37cd9bb7d/spec/v1/statement.md).

The local subset requires HTTP(S) predicate type URIs and an object predicate when present. Predicate content is opaque and hashed, not validated as SLSA provenance or another predicate schema. Extra resource-descriptor fields and other hash algorithms are explicitly unsupported and prevent a passing report. No DSSE, signature, signer identity, transparency log, trust policy or authenticity verification is implemented. A content-integrity pass is never a signed-attestation verification.

## Croissant 1.0 file references

Selector: `croissant-1.0-file-references-v1`; conformsTo is http://mlcommons.org/croissant/1.0 (specification published 2024-03-01). A fixed local context maps @vocab to https://schema.org/, cr to http://mlcommons.org/croissant/, and conformsTo to the Dublin Core URI. Remote or overridden contexts are rejected without fetching them. [Croissant 1.0 specification](https://docs.mlcommons.org/croissant/docs/croissant-spec.html).

Supported FileObjects declare @id, contentUrl, SHA-256 and byte contentSize in `N B` form. An explicit local binding maps each @id to its file. contentUrl is descriptive and is never fetched or interpreted as a local filesystem command. Hashes and lengths are independently compared with actual bytes. Optional RecordSet/Field declarations resolve source.fileObject.@id against declared FileObjects and accept a bounded extract.column selector. IDs must be unique across distributions, recordsets and fields. Broken references fail even when all files hash correctly.

This reference subset does not establish full JSON-LD/Croissant compliance, column existence, parsed record values, type correctness of dataset rows, license rights, remote equivalence or dataset quality. FileSet/archive extraction, transforms and alternative source expressions are unsupported. Do not claim a data loader or full upstream validator. The local context is deliberately narrower than the full Croissant context.

## Shared limits and reproducibility

Runtime is standard-library only. Files use the existing no-follow descriptor reader and must be regular, unaliased UTF-8 files beneath the selected trusted root: 64 KiB per file, 1 MiB total, at most 128 artifacts. Native binary datasets are outside this current reader profile. Reference JSON is bounded to 2 MiB via CLI, depth 32 and 30,000 nodes via API. Input bindings cannot be overwritten by --output. Unsupported fields/hash algorithms and digest/length/reference mismatch return exit 1; malformed schemas, paths or missing files return exit 2. Receipts omit original content and names; hashes are identifiers, not redaction guarantees.

Run `ai-artifact-evidence-validator --input examples/day3-intoto.json` and `examples/day3-croissant.json`. Tests independently use hashlib over actual fixture bytes, tamper files/declarations, break references and check output preservation. Day 4 expands the corpus; signature verification remains unsupported.
