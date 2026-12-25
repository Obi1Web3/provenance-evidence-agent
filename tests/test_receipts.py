"""Tests for cryptographic evidence receipts."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from src.query_agent import answer_query, main
from src.receipt import create_receipt, verify_receipt


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.query = "Where is BATCH-2026-001 from?"
        self.answer = answer_query(self.query)["answers"][0]

    def test_valid_receipt_is_stable_and_verifies(self):
        first = create_receipt(self.query, self.answer, "2026-12-25T12:00:00Z")
        second = create_receipt(self.query, self.answer, "2026-12-25T12:00:00Z")
        self.assertEqual(first, second)
        self.assertTrue(verify_receipt(first))

    def test_modified_answer_claim_is_detected(self):
        receipt = create_receipt(self.query, self.answer, "2026-12-25T12:00:00Z")
        receipt["answer"]["origin"] = "Tampered location"
        self.assertFalse(verify_receipt(receipt))

    def test_modified_batch_hash_is_detected(self):
        receipt = create_receipt(self.query, self.answer, "2026-12-25T12:00:00Z")
        receipt["fingerprint_sha256"] = "0x" + "0" * 64
        self.assertFalse(verify_receipt(receipt))

    def test_cli_writes_verifiable_receipt_json(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "receipt.json"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--receipt-out", str(output_path), self.query]), 0)
            receipts = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(len(receipts), 1)
            self.assertTrue(verify_receipt(receipts[0]))
            self.assertEqual(receipts[0]["query"], self.query)


if __name__ == "__main__":
    unittest.main()
