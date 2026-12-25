# Provenance Evidence Agent & Pipeline Diagnostics

Grounded Q&A and automated anomaly diagnostics over blockchain-anchored product fingerprint records.

## Architecture

- `src/query_agent.py` answers origin, sustainability, and batch lookup questions from records whose `status` is `VERIFIED`. Answers include the recorded batch ID, origin, fingerprint, and transaction hash as citations. Unsupported questions return `NO_EVIDENCE`.
- `src/diagnostics.py` reports missing attestations, malformed SHA-256 fingerprints, and unanchored transactions as JSON. It exits with status `1` when anomalies are found.
- The package and tests use only the Python standard library.

## CLI usage

Run these commands from the repository root:

```powershell
python -m src.query_agent "Where is BATCH-2026-001 from?"
python -m src.query_agent "What sustainability claim applies to BATCH-2026-001?"
python -m src.query_agent "Look up BATCH-2026-002"
python -m src.query_agent --data data/sample_batches.json "Show details for BATCH-2026-001"
python -m src.diagnostics
python -m src.diagnostics --data data/sample_batches.json
python -m unittest discover -s tests -v
```

The query CLI exits `0` for an evidence-backed answer and `1` for `NO_EVIDENCE`. Diagnostics exits `0` for a healthy dataset and `1` when it finds anomalies.
