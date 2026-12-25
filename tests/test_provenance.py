"""Unit tests for evidence queries and pipeline diagnostics."""

import json
import tempfile
import unittest
from pathlib import Path

from src.diagnostics import diagnose, main as diagnostics_main
from src.query_agent import answer_query, load_records


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.records = load_records()

    def test_verified_origin_query_has_citations(self):
        result = answer_query("Where is BATCH-2026-001 from?", self.records)
        self.assertEqual(result["status"], "OK")
        self.assertEqual(len(result["answers"]), 1)
        answer = result["answers"][0]
        self.assertEqual(answer["batch_id"], "BATCH-2026-001")
        self.assertEqual(answer["origin"], "Ogun State Agro-Processing Hub")
        self.assertTrue(answer["fingerprint_sha256"])
        self.assertTrue(answer["tx_hash"])

    def test_verified_sustainability_query_returns_recorded_claim(self):
        result = answer_query("What sustainability claim applies to BATCH-2026-001?", self.records)
        self.assertEqual(result["answers"][0]["sustainability_claim"], "100% solar-dried, zero-deforestation certified")

    def test_unverified_batch_is_rejected(self):
        result = answer_query("Look up BATCH-2026-002", self.records)
        self.assertEqual(result, {"query": "Look up BATCH-2026-002", "status": "NO_EVIDENCE", "answers": []})

    def test_unsupported_claim_is_not_invented(self):
        result = answer_query("Is BATCH-2026-001 fair trade?", self.records)
        self.assertEqual(result["status"], "NO_EVIDENCE")
        self.assertEqual(result["answers"], [])

    def test_missing_requested_claim_is_rejected_even_when_verified(self):
        record = dict(self.records[0])
        record.pop("sustainability_claim")
        result = answer_query("What sustainability claim applies to BATCH-2026-001?", [record])
        self.assertEqual(result["status"], "NO_EVIDENCE")
        self.assertEqual(result["answers"], [])

    def test_missing_citation_field_is_rejected(self):
        record = dict(self.records[0], tx_hash="")
        result = answer_query("Where is BATCH-2026-001 from?", [record])
        self.assertEqual(result["status"], "NO_EVIDENCE")

    def test_missing_data_has_no_evidence(self):
        result = answer_query("Where is BATCH-2099-999 from?", self.records)
        self.assertEqual(result["status"], "NO_EVIDENCE")

    def test_diagnostics_detects_sample_anomalies(self):
        report = diagnose(self.records)
        self.assertFalse(report["healthy"])
        types = {item["type"] for item in report["anomalies"]}
        self.assertIn("missing_attestation", types)
        self.assertIn("unanchored_transaction", types)

    def test_diagnostics_detects_malformed_hash(self):
        record = dict(self.records[0], fingerprint_sha256="0x1234")
        report = diagnose([record])
        self.assertEqual(report["anomaly_count"], 1)
        self.assertEqual(report["anomalies"][0]["type"], "malformed_sha256")

    def test_diagnostics_clean_records_are_healthy(self):
        report = diagnose([self.records[0]])
        self.assertTrue(report["healthy"])
        self.assertEqual(report["anomalies"], [])

    def test_diagnostics_cli_exit_code_and_json(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "batches.json"
            path.write_text(json.dumps([self.records[0]]), encoding="utf-8")
            self.assertEqual(diagnostics_main(["--data", str(path)]), 0)

    def test_diagnostics_cli_returns_one_for_anomalies(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "batches.json"
            path.write_text(json.dumps([self.records[1]]), encoding="utf-8")
            self.assertEqual(diagnostics_main(["--data", str(path)]), 1)


if __name__ == "__main__":
    unittest.main()
