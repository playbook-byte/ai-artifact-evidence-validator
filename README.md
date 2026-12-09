# AI Artifact Evidence Manifest Validator

Verify inline artifact hashes and the endpoints of declared evidence links.

![Implemented Day 1 workflow and observed CLI result](docs/images/day1-workflow.png)

## What works today

Versioned inline/filesystem manifests, bounded root-confined reads, hash/length checks, directed lineage-cycle detection and deterministic canonical metadata. The original inline profile remains supported.

This development checkpoint provides a local input-to-report workflow, original fixtures, positive and negative regressions, package installation and CI. Python 3.10+ is required. The runtime uses the Python standard library.

## Quick start

```bash
git clone https://github.com/playbook-byte/ai-artifact-evidence-validator.git
cd ai-artifact-evidence-validator
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
ai-artifact-evidence-validator --input examples/sample.json
```

Windows users can activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell. The installed CLI arguments are the same.

For source development, use the supported source entry point.

```bash
PYTHONPATH=src python3 -m ai_artifact_evidence --input examples/sample.json
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## End-to-end example

The original sample input is [examples/sample.json](examples/sample.json).

```json
{
  "artifacts": [
    {
      "id": "dataset",
      "content": "original synthetic fixture",
      "sha256": "cb2b25e93874e4d67b712288cdb7128faf2fc0f9f92b2cce9c87ca05958ca28f"
    },
    {
      "id": "evaluation",
      "content": "fixture result",
      "sha256": "bc4e5d54eb57cccf71e6b1e926ea7fe979ee04cdc883ba550ac827f576e89787"
    }
  ],
  "links": [
    {
      "from": "evaluation",
      "to": "dataset"
    }
  ]
}
```

The observed result is also saved in [examples/expected.json](examples/expected.json).

```json
{
  "artifacts": 2,
  "broken_link_indexes": [],
  "hash_mismatch_ids": [],
  "passed": true,
  "profile": "inline-artifact-lineage-v1",
  "signature_verification": "pending"
}
```

Write the same report to a local output file.

```bash
ai-artifact-evidence-validator --input examples/sample.json --output reports/sample.json
```

Output replacement is atomic after successful evaluation and serialization. Invalid input preserves an existing report. Input and output paths must differ. The JSON reader rejects duplicate object keys and nonfinite numbers, including numeric exponent overflow.

## Failure example

[examples/negative.json](examples/negative.json) contains an original deliberate failure case. The computed content hash differs from the declared digest. The expected process exit code is **1**.

```bash
ai-artifact-evidence-validator --input examples/negative.json
```

| Exit code | Meaning |
| --- | --- |
| 0 | The supported evaluation completed and passed. |
| 1 | The evaluation completed with a failed check. |
| 2 | Input/profile validation or file output failed. |

## Architecture

```mermaid
flowchart LR
    A[Original JSON fixture] --> B[Strict profile validation]
    B --> C[Deterministic evaluator]
    C --> D[Expected outcome checks]
    D --> E[JSON report and exit code]
```

`core.py` implements the local evaluation, and `cli.py` handles decoding, files and process status. The tests exercise the normal CLI as well as domain-specific failures. The README image was rendered from the sample command output for this checkpoint.

## Verification

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
python -m pip wheel --no-deps --wheel-dir dist .
```

The CI matrix runs Python 3.10 and 3.12, the regression suite, source example and installed console command. Local verification records the actual interpreter used. Larger fixture corpora and compatibility results will be reported with their versions and denominators when implemented.

## Supported scope and next milestones

Version 2 supports root-confined filesystem and inline UTF-8 artifacts, content bounds, lineage cycles and canonical integrity metadata. Day 3 adds pinned in-toto Statement v1 and Croissant 1.0 file-reference subsets. Full upstream validation, signatures and signer trust remain unsupported.

| Milestone | Declared scope |
| --- | --- |
| Day 1 | Inline artifact hashing, unique-ID/reference checks, tamper/dangling-link cases and JSON CLI. |
| Day 2 | Versioned manifest schema, root-confined filesystem artifacts, content length limits, cycle checks and deterministic canonical metadata. |
| Day 3 | Documented in-toto statement and Croissant-reference adapters with pinned schema versions and independently verified supported fields. |
| Day 4 | Fifty original complete/broken bundles, tampering, traversal, missing metadata and unsupported-signature cases. Report exact error categories. |
| Day 5 | End-to-end local bundle validation walkthrough, verification matrix, clean package install and release candidate. Report any signature mode that remains unsupported. |

Days 1–5 are implemented within the pinned offline profiles documented below. Version 0.5.0rc2 is a release candidate; read the acceptance walkthrough and known limits. Keep measured compatibility, security and performance tied to the exact code and fixtures used.

## Contributing and security

Read [CONTRIBUTING.md](CONTRIBUTING.md), [AGENTS.md](AGENTS.md) and [SECURITY.md](SECURITY.md). A useful contribution includes a reproducible input, expected result and regression check. Use original synthetic data or record the source and license of any reused fixture.

## Related work and provenance

The entry source, examples and diagram were newly authored for this project. These projects inform the proposed integration and comparison scope.

- [in-toto](https://github.com/in-toto/in-toto)
- [Croissant](https://github.com/mlcommons/croissant)

## License

Apache-2.0. See [LICENSE](LICENSE).

## Day 2 manifest and file workflow

```bash
ai-artifact-evidence-validator --input examples/day2.json
ai-artifact-evidence-validator --input examples/day2.json --root examples
python -m pip install -r requirements-dev.txt
python -m ruff format --check .
python -m ruff check .
PYTHONPATH=src python -m unittest discover -s tests -v
```

The version 2 manifest requires `schema_version: 2`, `artifacts`, `links` and
`metadata`. Artifacts require unique `id`, `kind`, lowercase `sha256`, exact
UTF-8 `bytes`, and exactly one `content` or root-relative `path`. Supported kinds
are `dataset`, `prompt`, `model_config`, `evaluation` and `report`. Links require
`from`, `to` and `relation` (`uses`, `derived_from`, `evaluates`). Metadata permits
only bounded `producer` and `purpose` strings. Unknown fields/versions and
duplicate artifact IDs or identical edges are rejected, not silently ignored.

At most 128 artifacts, 1,024 links, 64 KiB per artifact and 1 MiB total content
are supported. File reads use descriptor-relative no-follow traversal and reject
absolute/Windows paths, parent/dot/empty components, symlinks, hard links, special
files, invalid UTF-8 and oversized data. File mode requires a caller-selected
root; the CLI defaults to the manifest directory. Inline-only v2 evaluation
does not require filesystem access. Unsupported no-follow platforms are refused.
The selected root and its ancestors must be trusted. This is not a sandbox
against an attacker rewriting trusted regular files.

Hash and byte-length mismatches, missing edge endpoints and directed/self cycles
are completed failed evaluations (exit 1). Invalid schema/path/I/O is exit 2.
Graph traversal is iterative and accounts for multiple relation types without
counting a single dependency twice. The output cannot overwrite the manifest
or any referenced file artifact.

Canonical metadata sorts artifacts by ID, links by endpoint/relation and object
keys lexically. Compact finite JSON is encoded as UTF-8. The canonical digest
is independent of host root, artifact input order and metadata key order; it
represents declared metadata, while `artifact_receipts` contain independently
computed hashes/lengths. Paths, payload values and metadata values are absent
from reports; metadata itself is represented by a digest. Integrity hashes do
not establish authenticity, confidentiality, provenance truth or signer trust.
`signature_verification` is explicitly `unsupported`.

The [original mixed-source manifest](examples/day2.json) and
[observed report](examples/day2.expected.json) are reproducible locally. Tests
cover tampering, source exclusivity, traversal, symlinks, size/UTF-8 limits,
cycles, dangling edges and canonical order. CLI JSON is capped at 2 MiB.
Day 3 reference adapters are documented below. Signature verification and full upstream schema validation remain unsupported.

## Day 3 — in-toto and Croissant reference adapters

Run `ai-artifact-evidence-validator --input examples/day3-intoto.json` or `examples/day3-croissant.json`. [Schema pins, verified fields and explicit trust limits](docs/adapter-profiles.md) describe supported integrity checks. Signature and predicate claims are not verified.

## Day 4 — labelled corpus and measured results

Run `ai-artifact-evidence-validator --input examples/day4.json` for the deterministic corpus report. 50 labelled suite cases matched their status and report checks in the observed run. Read [method, baseline, denominators and limitations](docs/day4-benchmarks.md), [sanitized corpus](examples/day4.json), [deterministic expected report](examples/day4.expected.json) and [measured local results](benchmarks/day4-results.json).

`PYTHONPATH=src python tools/run_benchmark.py --timing` reproduces descriptive per-case latency. A corpus pass includes correctly rejected negative/invalid cases; it does not mean every underlying operation succeeded. Inputs are original synthetic fixtures. No live-provider probes or production-performance claims are included.

## Day 5 — original release-candidate walkthrough

Follow the [clean-clone, install, negative/recovery and packaging walkthrough](docs/release-candidate.md). The [fixture manifest](release/fixture-manifest.json), [profile matrix](release/profile-matrix.json) and [provenance record](release/provenance.json) define this candidate. `python tools/release_manifest.py` checks inventory; `python tools/check_release.py` builds and exercises both source-wheel and sdist-wheel installs. Private vulnerability reporting is configured in [SECURITY.md](SECURITY.md).

## Day 6 — 0.5.0rc2 maintenance candidate

Explicit bounded binary artifact integrity profile. Read the [profile contract, examples, failure semantics and limits](docs/day6-maintenance.md). This is a compatible maintenance milestone after the completed five-day offline scope. Existing `v0.5.0rc1` tags remain immutable. Run the full regression suite and `python tools/check_release.py` to verify fresh source-wheel and sdist-wheel installs, including Day 6 behavior.
