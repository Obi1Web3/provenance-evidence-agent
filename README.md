# Provenance Evidence Agent & Pipeline Diagnostics

Grounded Q&A and automated anomaly diagnostics over blockchain-anchored product fingerprint records.

## Architecture
1. **Evidence Query Engine (\src/query_agent.py\):** Answers origin and sustainability questions strictly from verified batch records, citing \atch_id\, \ingerprint_sha256\, and \	x_hash\.
2. **Pipeline Diagnostics (\src/diagnostics.py\):** Scans batch pipelines to surface missing fingerprints, unanchored records, or hash mismatches prior to audit time.
