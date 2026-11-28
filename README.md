# AI Artifact Evidence Manifest Validator

Verify inline artifact hashes and the endpoints of declared evidence links.

![Implemented Day 1 workflow and observed CLI result](docs/images/day1-workflow.png)

## What works today

Inline artifact hashing, unique-ID/reference checks, tamper/dangling-link cases and JSON CLI.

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

The profile checks inline UTF-8 hashes and lineage endpoints. Filesystem bundles, official attestation formats, signatures and signer trust remain future work.

| Milestone | Declared scope |
| --- | --- |
| Day 1 | Inline artifact hashing, unique-ID/reference checks, tamper/dangling-link cases and JSON CLI. |
| Day 2 | Versioned manifest schema, root-confined filesystem artifacts, content length limits, cycle checks and deterministic canonical metadata. |
| Day 3 | Documented in-toto statement and Croissant-reference adapters with pinned schema versions and independently verified supported fields. |
| Day 4 | Fifty original complete/broken bundles, tampering, traversal, missing metadata and unsupported-signature cases. Report exact error categories. |
| Day 5 | End-to-end local bundle validation walkthrough, verification matrix, clean package install and release candidate. Report any signature mode that remains unsupported. |

The later rows describe planned work. Keep measured compatibility, security and performance tied to the exact code and fixtures used.

## Contributing and security

Read [CONTRIBUTING.md](CONTRIBUTING.md), [AGENTS.md](AGENTS.md) and [SECURITY.md](SECURITY.md). A useful contribution includes a reproducible input, expected result and regression check. Use original synthetic data or record the source and license of any reused fixture.

## Related work and provenance

The entry source, examples and diagram were newly authored for this project. These projects inform the proposed integration and comparison scope.

- [in-toto](https://github.com/in-toto/in-toto)
- [Croissant](https://github.com/mlcommons/croissant)

## License

Apache-2.0. See [LICENSE](LICENSE).
