"""Evidence-grounded query helpers and CLI for provenance batch records."""

import argparse
import json
from pathlib import Path

from .receipt import create_receipt


DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data" / "sample_batches.json"


def _find_batch_id(query):
    """Find a batch token without relying on optional parsing packages."""
    folded = query.casefold()
    start = folded.find("batch-")
    if start < 0:
        return None
    end = start + len("batch-")
    while end < len(query) and (query[end].isalnum() or query[end] == "-"):
        end += 1
    return query[start:end]


def load_records(path=DEFAULT_DATA):
    """Load a JSON array of batch records from *path*."""
    with Path(path).open(encoding="utf-8") as stream:
        records = json.load(stream)
    if not isinstance(records, list) or any(not isinstance(item, dict) for item in records):
        raise ValueError("batch data must be a JSON array of objects")
    return records


def answer_query(query, records=None, data_path=DEFAULT_DATA):
    """Answer an origin, sustainability, or batch lookup from verified evidence.

    The result always contains an ``answers`` list. Each answer is a compact
    record with citations; unsupported questions return an empty list.
    """
    if records is None:
        records = load_records(data_path)
    if not isinstance(query, str) or not query.strip():
        return {"query": query, "status": "NO_EVIDENCE", "answers": []}

    text = query.casefold()
    batch_id = _find_batch_id(query)
    if batch_id:
        wanted_id = batch_id.casefold()
        candidates = [r for r in records if str(r.get("batch_id", "")).casefold() == wanted_id]
    else:
        candidates = list(records)

    verified = [r for r in candidates if r.get("status") == "VERIFIED"]
    asks_origin = any(word in text for word in ("origin", "where", "sourced", "from"))
    asks_sustainability = any(word in text for word in ("sustainab", "organic", "solar", "deforestation", "certif"))
    asks_lookup = any(word in text for word in ("lookup", "look up", "record", "details", "show", "tell me about"))
    if not (asks_origin or asks_sustainability or asks_lookup):
        verified = []

    answers = []
    for record in verified:
        # A verified label does not supply missing evidence fields. Require the
        # requested claim and the complete citation set before returning it.
        required_citations = ("batch_id", "origin", "fingerprint_sha256", "tx_hash")
        if any(not record.get(field) for field in required_citations):
            continue
        if asks_origin and not record.get("origin"):
            continue
        if asks_sustainability and not record.get("sustainability_claim"):
            continue
        item = {
            "batch_id": record.get("batch_id"),
            "origin": record.get("origin"),
            "fingerprint_sha256": record.get("fingerprint_sha256"),
            "tx_hash": record.get("tx_hash"),
        }
        if asks_sustainability:
            item["sustainability_claim"] = record.get("sustainability_claim")
        answers.append(item)

    return {
        "query": query,
        "status": "OK" if answers else "NO_EVIDENCE",
        "answers": answers,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Query verified provenance batch evidence")
    parser.add_argument("query", help="Plain-language origin, sustainability, or batch lookup question")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Path to batch JSON data")
    parser.add_argument("--receipt-out", type=Path, help="Write verification receipts as JSON to this path")
    args = parser.parse_args(argv)
    try:
        result = answer_query(args.query, data_path=args.data)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.receipt_out:
        receipts = [create_receipt(result["query"], answer) for answer in result["answers"]]
        try:
            args.receipt_out.write_text(json.dumps(receipts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except OSError as exc:
            parser.error(str(exc))
    return 0 if result["status"] == "OK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
