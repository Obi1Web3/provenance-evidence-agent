"""Build complete JSON or Markdown provenance compliance bundles."""

import argparse
import json
from pathlib import Path

try:
    from .diagnostics import diagnose
    from .receipt import verify_receipt
except ImportError:  # Supports direct execution from the repository root.
    from diagnostics import diagnose
    from receipt import verify_receipt


def _load_ledger(path):
    with Path(path).open(encoding="utf-8") as stream:
        records = json.load(stream)
    if not isinstance(records, list) or any(not isinstance(record, dict) for record in records):
        raise ValueError("ledger must be a JSON array of objects")
    return records


def _load_receipts(path):
    if path is None:
        return None
    with Path(path).open(encoding="utf-8") as stream:
        receipts = json.load(stream)
    if isinstance(receipts, dict):
        receipts = receipts.get("receipts", [receipts])
    if not isinstance(receipts, list):
        raise ValueError("receipt file must contain a receipt object or array")
    return receipts


def build_compliance_report(ledger_path, receipts_path=None):
    """Collect ledger diagnostics, verified summaries, and receipt checks."""
    records = _load_ledger(ledger_path)
    diagnostics = diagnose(records)
    verified_batches = [
        {
            "batch_id": record.get("batch_id"),
            "origin": record.get("origin"),
            "sustainability_claim": record.get("sustainability_claim"),
            "fingerprint_sha256": record.get("fingerprint_sha256"),
            "tx_hash": record.get("tx_hash"),
        }
        for record in records
        if record.get("status") == "VERIFIED"
    ]
    receipts = _load_receipts(receipts_path)
    if receipts is None:
        receipt_status = {
            "provided": False,
            "total": 0,
            "valid": 0,
            "invalid": 0,
            "all_valid": None,
            "results": [],
        }
    else:
        results = [
            {"index": index, "valid": verify_receipt(receipt)}
            for index, receipt in enumerate(receipts)
        ]
        valid_count = sum(result["valid"] for result in results)
        receipt_status = {
            "provided": True,
            "total": len(results),
            "valid": valid_count,
            "invalid": len(results) - valid_count,
            "all_valid": valid_count == len(results),
            "results": results,
        }
    compliant = diagnostics["healthy"] and receipt_status["all_valid"] is True
    return {
        "report_type": "provenance_compliance_bundle",
        "compliant": compliant,
        "diagnostics": diagnostics,
        "verified_batch_count": len(verified_batches),
        "verified_batches": verified_batches,
        "receipt_verification": receipt_status,
    }


def render_markdown(report):
    """Render a compliance bundle as a human-readable Markdown report."""
    health = "PASS" if report["diagnostics"]["healthy"] else "FAIL"
    receipt = report["receipt_verification"]
    receipt_summary = (
        "Not provided"
        if not receipt["provided"]
        else "{valid}/{total} valid".format(valid=receipt["valid"], total=receipt["total"])
    )
    lines = [
        "# Provenance Compliance Audit",
        "",
        "- Overall compliance: **{0}**".format("PASS" if report["compliant"] else "FAIL"),
        "- Diagnostics health: **{0}** ({1} anomalies)".format(health, report["diagnostics"]["anomaly_count"]),
        "- Verified batches: **{0}**".format(report["verified_batch_count"]),
        "- Receipt verification: **{0}**".format(receipt_summary),
        "",
        "## Verified batches",
        "",
        "| Batch ID | Origin | Sustainability claim | Fingerprint SHA-256 | Transaction hash |",
        "| --- | --- | --- | --- | --- |",
    ]
    for batch in report["verified_batches"]:
        fields = ("batch_id", "origin", "sustainability_claim", "fingerprint_sha256", "tx_hash")
        cells = [str(batch.get(key) or "").replace("|", "\\|").replace("\r", " ").replace("\n", " ") for key in fields]
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(["", "## Diagnostics", ""])
    if report["diagnostics"]["anomalies"]:
        lines.extend(["| Type | Batch ID | Field |", "| --- | --- | --- |"])
        for anomaly in report["diagnostics"]["anomalies"]:
            cells = [str(anomaly.get(key) or "").replace("|", "\\|") for key in ("type", "batch_id", "field")]
            lines.append("| " + " | ".join(cells) + " |")
    else:
        lines.append("No anomalies found.")
    lines.extend(["", "## Receipt verification", ""])
    if not receipt["provided"]:
        lines.append("No receipt file was supplied.")
    elif not receipt["results"]:
        lines.append("The supplied receipt file contains no receipts.")
    else:
        lines.extend(["| Receipt index | Verification |", "| --- | --- |"])
        for result in receipt["results"]:
            lines.append("| {0} | {1} |".format(result["index"], "PASS" if result["valid"] else "FAIL"))
    return "\n".join(lines) + "\n"


def export_bundle(ledger_path, output_format="json", receipts_path=None, output_path=None):
    """Create, optionally write, and return a JSON or Markdown bundle."""
    if output_format not in ("json", "md"):
        raise ValueError("format must be 'json' or 'md'")
    report = build_compliance_report(ledger_path, receipts_path)
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n" if output_format == "json" else render_markdown(report)
    if output_path is not None:
        destination = Path(output_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered, encoding="utf-8")
    return rendered


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export a provenance compliance bundle")
    parser.add_argument("--ledger", type=Path, required=True, help="Batch JSON ledger")
    parser.add_argument("--receipts", type=Path, help="Receipt JSON object or array to verify")
    parser.add_argument("--format", choices=("json", "md"), default="json", help="Report output format")
    parser.add_argument("--output", type=Path, help="Write report to this path instead of stdout")
    args = parser.parse_args(argv)
    try:
        rendered = export_bundle(args.ledger, args.format, args.receipts, args.output)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    if args.output is None:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
