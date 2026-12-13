#!/usr/bin/env python3
"""Run a read-only SQL query against the Genealogy Intelligence BigQuery dataset."""

from __future__ import annotations

import argparse
import json
import os
from dotenv import load_dotenv
from google.cloud import bigquery


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a BigQuery SQL query.")
    parser.add_argument("sql", help="SQL query string")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output JSON rows")
    parser.add_argument("--limit", type=int, default=50, help="Max rows to print")
    args = parser.parse_args()

    load_dotenv()
    project_id = os.environ["GCP_PROJECT_ID"]
    client = bigquery.Client(project=project_id)
    rows = list(client.query(args.sql).result())

    if args.as_json:
        print(json.dumps([dict(r) for r in rows[: args.limit]], indent=2, default=str))
        return

    if not rows:
        print("(0 rows)")
        return

    cols = list(rows[0].keys())
    print(" | ".join(cols))
    print("-" * (sum(len(c) for c in cols) + 3 * (len(cols) - 1)))
    for r in rows[: args.limit]:
        print(" | ".join(str(r[c]) for c in cols))
    if len(rows) > args.limit:
        print(f"... ({len(rows) - args.limit} more rows omitted; pass --limit to show more)")


if __name__ == "__main__":
    main()
