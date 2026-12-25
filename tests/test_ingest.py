"""Tests for sensor batch ingestion and audit exports."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from src.ingest import append_verified_batch, canonical_sha256, export_audit_summary, validate_payload


class IngestTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "batch_id": "BATCH-2026-003",
            "origin": "Kano Test Farm",
            "sustainability_claim": "Rain-fed crop",
            "sensor_readings": {"temperature_c": 25.5, "humidity": 61, "samples": [2, 1]},
        }

    def test_canonical_sha256_is_stable_across_key_order(self):
        first = canonical_sha256({"x": 1, "y": {"a": 2, "b": 3}})
        second = canonical_sha256({"y": {"b": 3, "a": 2}, "x": 1})
        self.assertEqual(first, second)
        expected = hashlib.sha256(b'{"humidity":61,"samples":[2,1],"temperature_c":25.5}').hexdigest()
        self.assertEqual(canonical_sha256(self.payload["sensor_readings"]), "0x" + expected)

    def test_valid_payload_gets_fingerprint_and_verified_status(self):
        record = validate_payload(self.payload)
        self.assertEqual(record["status"], "VERIFIED")
        self.assertEqual(record["fingerprint_sha256"], canonical_sha256(self.payload["sensor_readings"]))
        self.assertEqual(record["tx_hash"], "")

    def test_missing_or_invalid_schema_is_rejected(self):
        invalid = dict(self.payload)
        invalid.pop("origin")
        with self.assertRaisesRegex(ValueError, "origin"):
            validate_payload(invalid)
        invalid = dict(self.payload, sensor_readings="not-json-data")
        with self.assertRaisesRegex(ValueError, "sensor_readings"):
            validate_payload(invalid)

    def test_ingestion_appends_to_existing_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "ledger.json"
            ledger.write_text(json.dumps([{"batch_id": "BATCH-OLD"}]), encoding="utf-8")
            record = append_verified_batch(self.payload, ledger)
            contents = json.loads(ledger.read_text(encoding="utf-8"))
            self.assertEqual(len(contents), 2)
            self.assertEqual(contents[-1], record)

    def test_ingestion_creates_ledger_and_exports_markdown(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "nested" / "ledger.json"
            audit = Path(directory) / "reports" / "audit.md"
            append_verified_batch(self.payload, ledger)
            summary = export_audit_summary(ledger, audit)
            self.assertEqual(audit.read_text(encoding="utf-8"), summary)
            self.assertIn("# Provenance Batch Audit Summary", summary)
            self.assertIn("BATCH-2026-003", summary)
            self.assertIn(canonical_sha256(self.payload["sensor_readings"]), summary)


if __name__ == "__main__":
    unittest.main()
