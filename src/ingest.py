"""Validate sensor batch payloads and append fingerprinted records to a ledger."""

import argparse
import hashlib
import json
from pathlib import Path


REQUIRED_FIELDS = ("batch_id", "origin", "sustainability_claim", "sensor_readings")


def canonical_sha256(value):
    """Hash JSON data using stable key ordering and compact UTF-8 encoding."""
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "0x" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_payload(payload):
    """Validate the required ingestion fields and return a normalized record."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a JSON object")
    missing = [field for field in REQUIRED_FIELDS if field not in payload]
    if missing:
        raise ValueError("missing required fields: " + ", ".join(missing))
    for field in REQUIRED_FIELDS[:3]:
        if not isinstance(payload[field], str) or not payload[field].strip():
            raise ValueError(field + " must be a non-empty string")
    if not isinstance(payload["sensor_readings"], (dict, list)):
        raise ValueError("sensor_readings must be a JSON object or array")
    if "tx_hash" in payload and not isinstance(payload["tx_hash"], str):
        raise ValueError("tx_hash must be a string when provided")

    record = dict(payload)
    record["fingerprint_sha256"] = canonical_sha256(payload["sensor_readings"])
    # Ingestion verifies the supplied data and its fingerprint. It does not
    # manufacture an external blockchain transaction anchor.
    record["tx_hash"] = payload.get("tx_hash", "")
    record["status"] = "VERIFIED"
    return record


def append_verified_batch(payload, ledger_path):
    """Validate *payload*, append it to a JSON ledger, and return the record."""
    record = validate_payload(payload)
    path = Path(ledger_path)
    if path.exists():
        with path.open(encoding="utf-8") as stream:
            ledger = json.load(stream)
        if not isinstance(ledger, list) or any(not isinstance(item, dict) for item in ledger):
            raise ValueError("ledger must be a JSON array of objects")
    else:
        ledger = []
    ledger.append(record)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return record


def export_audit_summary(ledger_path, output_path):
    """Write and return a readable Markdown summary of a JSON batch ledger."""
    with Path(ledger_path).open(encoding="utf-8") as stream:
        ledger = json.load(stream)
    if not isinstance(ledger, list) or any(not isinstance(item, dict) for item in ledger):
        raise ValueError("ledger must be a JSON array of objects")
    lines = [
        "# Provenance Batch Audit Summary",
        "",
        "Total batches: " + str(len(ledger)),
        "",
        "| Batch ID | Origin | Sustainability claim | SHA-256 fingerprint | Status | Transaction hash |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in ledger:
        values = (
            item.get("batch_id", ""),
            item.get("origin", ""),
            item.get("sustainability_claim", ""),
            item.get("fingerprint_sha256", ""),
            item.get("status", ""),
            item.get("tx_hash", ""),
        )
        cells = [str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ") for value in values]
        lines.append("| " + " | ".join(cells) + " |")
    summary = "\n".join(lines) + "\n"
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(summary, encoding="utf-8")
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fingerprint and ingest a provenance sensor batch")
    parser.add_argument("payload", type=Path, help="JSON payload file")
    parser.add_argument("--ledger", type=Path, required=True, help="Target JSON ledger path")
    parser.add_argument("--audit", type=Path, help="Optional Markdown audit summary output path")
    args = parser.parse_args(argv)
    try:
        with args.payload.open(encoding="utf-8") as stream:
            payload = json.load(stream)
        record = append_verified_batch(payload, args.ledger)
        if args.audit:
            export_audit_summary(args.ledger, args.audit)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(json.dumps(record, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
