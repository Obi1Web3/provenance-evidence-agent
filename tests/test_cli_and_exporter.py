"""End-to-end coverage for the unified CLI and compliance exporter."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from src.cli import main
from src.receipt import verify_receipt


class CliAndExporterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.ledger = self.root / "ledger.json"
        self.records = [{
            "batch_id": "BATCH-TEST-001",
            "origin": "Test Cooperative",
            "sustainability_claim": "Rain-fed",
            "sensor_readings": {"temperature": 22, "humidity": 55},
            "fingerprint_sha256": "0x" + "a" * 64,
            "tx_hash": "0x" + "b" * 64,
            "status": "VERIFIED",
        }]
        self.ledger.write_text(json.dumps(self.records), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def run_cli(self, arguments):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            try:
                code = main(arguments)
            except SystemExit as exit_result:
                code = exit_result.code
        return code, output.getvalue()

    def test_top_level_and_subcommand_help(self):
        code, output = self.run_cli(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("query, diagnose, ingest, or export", output)
        code, output = self.run_cli(["export", "--help"])
        self.assertEqual(code, 0)
        self.assertIn("--format", output)

    def test_query_subcommand_writes_receipt(self):
        data = self.root / "query_data.json"
        data.write_text(json.dumps(self.records), encoding="utf-8")
        receipt_path = self.root / "receipts.json"
        code, output = self.run_cli([
            "query", "--data", str(data), "--receipt-out", str(receipt_path),
            "Where is BATCH-TEST-001 from?",
        ])
        self.assertEqual(code, 0)
        self.assertIn("Test Cooperative", output)
        receipts = json.loads(receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(len(receipts), 1)
        self.assertTrue(verify_receipt(receipts[0]))

    def test_diagnose_subcommand_outputs_health_json(self):
        code, output = self.run_cli(["diagnose", "--data", str(self.ledger)])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(output)["healthy"])

    def test_ingest_subcommand_appends_verified_record(self):
        payload = self.root / "payload.json"
        payload.write_text(json.dumps({
            "batch_id": "BATCH-TEST-002",
            "origin": "Another Farm",
            "sustainability_claim": "Compost supported",
            "sensor_readings": {"temperature": 24},
        }), encoding="utf-8")
        code, output = self.run_cli(["ingest", str(payload), "--ledger", str(self.ledger)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["status"], "VERIFIED")
        self.assertEqual(len(json.loads(self.ledger.read_text(encoding="utf-8"))), 2)

    def test_export_json_and_markdown_formats(self):
        json_path = self.root / "reports" / "bundle.json"
        code, output = self.run_cli([
            "export", "--ledger", str(self.ledger), "--format", "json", "--output", str(json_path),
        ])
        self.assertEqual(code, 0)
        report = json.loads(json_path.read_text(encoding="utf-8"))
        self.assertEqual(report["verified_batch_count"], 1)
        self.assertFalse(report["receipt_verification"]["provided"])

        code, output = self.run_cli(["export", "--ledger", str(self.ledger), "--format", "md"])
        self.assertEqual(code, 0)
        self.assertIn("# Provenance Compliance Audit", output)
        self.assertIn("BATCH-TEST-001", output)

    def test_end_to_end_receipt_verification_in_export(self):
        data = self.root / "query_data.json"
        data.write_text(json.dumps(self.records), encoding="utf-8")
        receipt_path = self.root / "receipts.json"
        self.run_cli([
            "query", "--data", str(data), "--receipt-out", str(receipt_path),
            "Where is BATCH-TEST-001 from?",
        ])
        code, output = self.run_cli([
            "export", "--ledger", str(self.ledger), "--receipts", str(receipt_path), "--format", "json",
        ])
        self.assertEqual(code, 0)
        report = json.loads(output)
        self.assertTrue(report["receipt_verification"]["all_valid"])
        self.assertEqual(report["receipt_verification"]["valid"], 1)
        self.assertTrue(report["compliant"])


if __name__ == "__main__":
    unittest.main()
