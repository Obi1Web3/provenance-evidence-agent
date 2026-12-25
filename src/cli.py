"""Unified entry point for provenance queries, diagnostics, ingestion, and export."""

import argparse
import sys

from . import audit_exporter, diagnostics, ingest, query_agent


COMMANDS = {
    "query": query_agent.main,
    "diagnose": diagnostics.main,
    "ingest": ingest.main,
    "export": audit_exporter.main,
}


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(
        description="Provenance Evidence Agent command line",
        epilog=(
            "Examples:\n"
            "  python -m src.cli query --receipt-out receipts.json 'Where is BATCH-2026-001 from?'\n"
            "  python -m src.cli diagnose --data data/sample_batches.json\n"
            "  python -m src.cli ingest data/incoming_batch.json --ledger data/ledger.json --audit reports/ingest.md\n"
            "  python -m src.cli export --ledger data/ledger.json --receipts receipts.json --format md --output reports/compliance.md"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("command", choices=tuple(COMMANDS), help="query, diagnose, ingest, or export")
    if not arguments or arguments[0] in ("-h", "--help"):
        parser.print_help()
        return 0
    args = parser.parse_args(arguments[:1])
    return COMMANDS[args.command](arguments[1:])


if __name__ == "__main__":
    raise SystemExit(main())
