"""Deterministic SHA-256 receipts for evidence-grounded answers."""

from datetime import datetime, timezone
import hashlib
import hmac
import json


def _canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _digest(payload):
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def _is_utc_timestamp(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        return False
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        return False
    return parsed.utcoffset() == timezone.utc.utcoffset(parsed)


def create_receipt(query, answer, timestamp=None):
    """Create a verifiable receipt binding a query to one matched answer.

    Pass an ISO 8601 UTC *timestamp* for reproducible output. When omitted,
    the current UTC time is recorded.
    """
    if timestamp is None:
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    elif not _is_utc_timestamp(timestamp):
        raise ValueError("timestamp must be a valid ISO 8601 UTC string ending in Z")
    payload = {
        "query": query,
        "batch_id": answer["batch_id"],
        "fingerprint_sha256": answer["fingerprint_sha256"],
        "tx_hash": answer["tx_hash"],
        "timestamp_utc": timestamp,
        "answer": answer,
    }
    return {**payload, "receipt_sha256": _digest(payload)}


def verify_receipt(receipt):
    """Return True only when a receipt has a valid digest and matching claims."""
    if not isinstance(receipt, dict):
        return False
    required = ("query", "batch_id", "fingerprint_sha256", "tx_hash", "timestamp_utc", "answer", "receipt_sha256")
    if any(key not in receipt for key in required):
        return False
    if not _is_utc_timestamp(receipt["timestamp_utc"]):
        return False
    answer = receipt["answer"]
    if not isinstance(answer, dict):
        return False
    if any(receipt[field] != answer.get(field) for field in ("batch_id", "fingerprint_sha256", "tx_hash")):
        return False
    payload = {key: receipt[key] for key in required if key != "receipt_sha256"}
    try:
        return hmac.compare_digest(_digest(payload), receipt["receipt_sha256"])
    except (TypeError, ValueError):
        return False
