#!/usr/bin/env python3
"""Normalize unique historical place strings in BigQuery using Vertex AI Gemini.

Privacy-first: sends ONLY unique `full_place_path` strings (never personal names
or living-relative PII) to Gemini, storing results in a separate
`place_normalizations` table that is preserved across tree reloads.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.api_core.exceptions import NotFound
from google.cloud import bigquery

NORM_SCHEMA = [
    bigquery.SchemaField("full_place_path", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("normalized_country", "STRING"),
    bigquery.SchemaField("normalized_region", "STRING"),
    bigquery.SchemaField("model_id", "STRING"),
    bigquery.SchemaField("updated_at", "TIMESTAMP"),
]

SYSTEM_INSTRUCTION = """You are a historical geography and genealogy place normalizer.
Given a JSON array of raw place strings from family tree records, return a JSON array of objects
with the exact same length and order. Each object must have:
- "full_place_path": the exact input string verbatim
- "normalized_country": modern sovereign country name in English (e.g. "United States", "Germany", "United Kingdom", "Ireland", "Canada", "Indonesia", "Netherlands", "Unknown"). Map historical polities like Prussia, Bavaria, Kingdom of Württemberg, Hesse-Darmstadt -> "Germany"; England/Scotland/Wales -> "United Kingdom".
- "normalized_region": modern or canonical first-level state/province/historic region (e.g. "Ohio", "Bavaria", "England", "Ontario", "Java", or "Unknown" if only a country or unclear).
Return ONLY valid JSON."""


def ensure_norm_table(client: bigquery.Client, table_id: str) -> None:
    try:
        client.get_table(table_id)
    except NotFound:
        client.create_table(bigquery.Table(table_id, schema=NORM_SCHEMA))
        print(f"[CREATED] {table_id}")


def fetch_unnormalized_places(client: bigquery.Client, project_id: str, dataset_id: str) -> list[str]:
    sql = f"""
    SELECT DISTINCT p.full_place_path
    FROM `{project_id}.{dataset_id}.places` p
    LEFT JOIN `{project_id}.{dataset_id}.place_normalizations` pn
      ON p.full_place_path = pn.full_place_path
    WHERE p.full_place_path IS NOT NULL
      AND TRIM(p.full_place_path) != ''
      AND pn.full_place_path IS NULL
    ORDER BY p.full_place_path
    """
    return [row.full_place_path for row in client.query(sql).result()]


def resolve_model(ai_client: genai.Client, preferred: str) -> str:
    candidates = [preferred, "gemini-2.5-flash", "gemini-2.0-flash"]
    seen = set()
    for model in candidates:
        if not model or model in seen:
            continue
        seen.add(model)
        try:
            resp = ai_client.models.generate_content(
                model=model,
                contents='Return JSON: [{"ok": true}]',
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.0,
                ),
            )
            if resp.text:
                print(f"[OK] Using Vertex AI model: {model}")
                return model
        except Exception as exc:
            print(f"[WARN] Model {model} unavailable ({exc.__class__.__name__}: {str(exc)[:140]})")
    raise RuntimeError("No usable Gemini model found on Vertex AI.")


def normalize_batch(ai_client: genai.Client, model: str, batch: list[str]) -> list[dict]:
    prompt = json.dumps(batch, ensure_ascii=False)
    for attempt in range(3):
        try:
            resp = ai_client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                    temperature=0.0,
                    thinking_config=types.ThinkingConfig(thinking_level="LOW"),
                ),
            )
            data = json.loads(resp.text)
            if isinstance(data, list):
                by_key = {
                    item.get("full_place_path"): item
                    for item in data
                    if isinstance(item, dict) and item.get("full_place_path")
                }
                now_iso = datetime.now(timezone.utc).isoformat()
                rows = []
                for raw in batch:
                    item = by_key.get(raw)
                    if item is None and len(data) == len(batch):
                        # Fallback to positional match if minor whitespace drift
                        idx = batch.index(raw)
                        if isinstance(data[idx], dict):
                            item = data[idx]
                    rows.append({
                        "full_place_path": raw,
                        "normalized_country": (item or {}).get("normalized_country") or "Unknown",
                        "normalized_region": (item or {}).get("normalized_region") or "Unknown",
                        "model_id": model,
                        "updated_at": now_iso,
                    })
                return rows
        except Exception as exc:
            if attempt == 2:
                raise
            print(f"  [RETRY {attempt + 1}] {exc.__class__.__name__}: {str(exc)[:120]}")
            time.sleep(2 ** attempt)
    return []


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize unique place strings via Vertex AI Gemini.")
    parser.add_argument("--batch-size", type=int, default=60, help="Unique places per Gemini request")
    parser.add_argument("--workers", type=int, default=8, help="Concurrent Gemini batch workers")
    parser.add_argument("--limit", type=int, default=0, help="Optional max places to process (0 = all)")
    args = parser.parse_args()

    load_dotenv()
    project_id = os.environ["GCP_PROJECT_ID"]
    dataset_id = os.environ.get("BQ_DATASET", "genealogy")
    vertex_location = os.environ.get("VERTEX_LOCATION", "global")
    preferred_model = os.environ.get("GEMINI_MODEL", "gemini-4-hydrogen")

    bq = bigquery.Client(project=project_id)
    table_id = f"{project_id}.{dataset_id}.place_normalizations"
    ensure_norm_table(bq, table_id)

    unnormalized = fetch_unnormalized_places(bq, project_id, dataset_id)
    if args.limit > 0:
        unnormalized = unnormalized[: args.limit]
    total = len(unnormalized)
    print(f"=== Found {total:,} unnormalized unique places ===", flush=True)
    if total == 0:
        return

    ai_client = genai.Client(vertexai=True, project=project_id, location=vertex_location)
    model = resolve_model(ai_client, preferred_model)

    job_config = bigquery.LoadJobConfig(
        schema=NORM_SCHEMA,
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
    )

    batches = [unnormalized[i : i + args.batch_size] for i in range(0, total, args.batch_size)]
    processed = 0
    pending_rows: list[dict] = []

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        future_map = {pool.submit(normalize_batch, ai_client, model, b): b for b in batches}
        for fut in as_completed(future_map):
            rows = fut.result()
            pending_rows.extend(rows)
            processed += len(rows)
            if len(pending_rows) >= 480 or processed == total:
                bq.load_table_from_json(pending_rows, table_id, job_config=job_config).result()
                pending_rows.clear()
                print(f"  [OK] {processed:>5,} / {total:,} places normalized & saved", flush=True)

    print(f"=== Completed: {processed:,} places written to {table_id} ===", flush=True)


if __name__ == "__main__":
    main()
