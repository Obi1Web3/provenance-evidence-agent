"""Machine-readable provenance pipeline diagnostics and CLI."""

import argparse
import json
from pathlib import Path

try:
    from .query_agent import DEFAULT_DATA, load_records
except ImportError:  # Supports ``python src/diagnostics.py`` from the repo root.
    from query_agent import DEFAULT_DATA, load_records


def _valid_sha256(value):
    if not isinstance(value, str):
        return False
    encoded = value[2:] if value.startswith(("0x", "0X")) else value
    if len(encoded) != 64:
        return False
    try:
        bytes.fromhex(encoded)
    except ValueError:
        return False
    return True


def diagnose(records):
    """Return a JSON-serializable report of attestation and anchoring issues."""
    anomalies = []
    for index, record in enumerate(records):
        batch_id = record.get("batch_id") or None
        fingerprint = record.get("fingerprint_sha256")
        if not fingerprint:
            anomalies.append({"type": "missing_attestation", "batch_id": batch_id, "field": "fingerprint_sha256"})
        elif not _valid_sha256(fingerprint):
            anomalies.append({"type": "malformed_sha256", "batch_id": batch_id, "field": "fingerprint_sha256"})
        if not record.get("tx_hash"):
            anomalies.append({"type": "unanchored_transaction", "batch_id": batch_id, "field": "tx_hash"})
        if record.get("status") != "VERIFIED":
            anomalies.append({"type": "missing_attestation", "batch_id": batch_id, "field": "status"})
    return {"total_records": len(records), "anomaly_count": len(anomalies), "healthy": not anomalies, "anomalies": anomalies}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Diagnose provenance batch evidence")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Path to batch JSON data")
    args = parser.parse_args(argv)
    try:
        report = diagnose(load_records(args.data))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 1 if report["anomalies"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
