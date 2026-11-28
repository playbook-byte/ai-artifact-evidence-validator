# AI Artifact Evidence Manifest Validator

A local fixture entry point for check references between datasets, prompts, model configurations and evaluation results.

## Current scope

Inline artifact hashing, unique-ID/reference checks, tamper/dangling-link cases and JSON CLI.

Day 1 verifies inline content consistency and existing edge endpoints. Filesystem bundle loading, official attestation schema compatibility, signature verification and signer trust policies are pending.

## Run from source

Python 3.10 or later is required. The fixture command uses the standard library.

```bash
PYTHONPATH=src python3 -m ai_artifact_evidence --input examples/sample.json
PYTHONPATH=src python3 -m ai_artifact_evidence --input examples/sample.json --output reports/sample.json
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

An installed package also exposes `ai-artifact-evidence-validator --input examples/sample.json`. Package installation uses the declared setuptools build backend.

The CLI returns 0 for a passed supported evaluation, 1 for a completed evaluation with a failed check, and 2 for invalid input or output failure. JSON reports are deterministic for the same input. An output file is replaced atomically after evaluation. Existing output is retained on input-validation failure. Input and output paths must differ.

## Input and interpretation

A local inline UTF-8 artifact list with SHA-256 digests and lineage edges. All files and signatures remain local-profile scope on Day 1.

The included fixture is original synthetic data. Keep real credentials, private traces and employer source outside public examples. The current local profile and supported behavior are defined by the source and regression tests. The version is a development checkpoint.

## Provenance and related work

Source and examples in this entry point were newly authored for this project. Existing projects inform the comparison and proposed integration scope. Their license obligations apply to any later reused source or fixtures.

- [in-toto](https://github.com/in-toto/in-toto)
- [Croissant](https://github.com/mlcommons/croissant)

## License

Apache-2.0. See LICENSE.
