#!/usr/bin/env python3
"""Provision the private GCS bucket and BigQuery dataset for Genealogy Intelligence.

Reads configuration from .env (gitignored). Supports --dry-run (default) and --apply.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from dotenv import load_dotenv
from google.api_core.exceptions import Conflict, NotFound
from google.cloud import bigquery, storage


def load_config() -> dict[str, str]:
    load_dotenv()
    cfg = {
        "project_id": os.environ["GCP_PROJECT_ID"],
        "region": os.environ.get("GCP_REGION", "asia-southeast1"),
        "bucket_name": os.environ["GCS_BUCKET"],
        "dataset_id": os.environ.get("BQ_DATASET", "genealogy"),
    }
    return cfg


def ensure_bucket(project_id: str, bucket_name: str, region: str, apply: bool) -> None:
    client = storage.Client(project=project_id)
    try:
        bucket = client.get_bucket(bucket_name)
        print(f"[OK] GCS bucket gs://{bucket_name} already exists (location={bucket.location}).")
        if apply:
            changed = False
            if not bucket.iam_configuration.uniform_bucket_level_access_enabled:
                bucket.iam_configuration.uniform_bucket_level_access_enabled = True
                changed = True
            if bucket.iam_configuration.public_access_prevention != "enforced":
                bucket.iam_configuration.public_access_prevention = "enforced"
                changed = True
            if not bucket.versioning_enabled:
                bucket.versioning_enabled = True
                changed = True
            if changed:
                bucket.patch()
                print(f"[UPDATED] Enabled uniform access, public access prevention, and versioning on gs://{bucket_name}.")
    except NotFound:
        if not apply:
            print(f"[DRY-RUN] Would create private GCS bucket gs://{bucket_name} in {region} (uniform access + versioning).")
            return
        bucket = client.bucket(bucket_name)
        bucket.iam_configuration.uniform_bucket_level_access_enabled = True
        bucket.iam_configuration.public_access_prevention = "enforced"
        bucket.versioning_enabled = True
        client.create_bucket(bucket, location=region)
        print(f"[CREATED] Private GCS bucket gs://{bucket_name} in {region} (uniform access + versioning).")


def ensure_dataset(project_id: str, dataset_id: str, region: str, apply: bool) -> None:
    client = bigquery.Client(project=project_id)
    full_id = f"{project_id}.{dataset_id}"
    try:
        ds = client.get_dataset(full_id)
        print(f"[OK] BigQuery dataset {full_id} already exists (location={ds.location}).")
    except NotFound:
        if not apply:
            print(f"[DRY-RUN] Would create BigQuery dataset {full_id} in {region}.")
            return
        ds = bigquery.Dataset(full_id)
        ds.location = region
        ds.description = "Genealogy Intelligence: deterministic Gramps XML graph + Gemini place normalizations."
        try:
            client.create_dataset(ds, exists_ok=True)
            print(f"[CREATED] BigQuery dataset {full_id} in {region}.")
        except Conflict:
            print(f"[OK] BigQuery dataset {full_id} already exists.")


def upload_gramps_files(project_id: str, bucket_name: str, data_dir: Path, apply: bool) -> None:
    gramps_files = sorted(data_dir.glob("*.gramps"))
    if not gramps_files:
        print(f"[WARN] No .gramps files found in {data_dir} to upload.")
        return
    client = storage.Client(project=project_id)
    bucket = client.bucket(bucket_name)
    for path in gramps_files:
        blob_name = f"gramps/{path.name}"
        if not apply:
            print(f"[DRY-RUN] Would upload {path} -> gs://{bucket_name}/{blob_name}")
            continue
        blob = bucket.blob(blob_name)
        blob.upload_from_filename(str(path))
        print(f"[UPLOADED] {path.name} -> gs://{bucket_name}/{blob_name} ({path.stat().st_size:,} bytes)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision GCS bucket and BigQuery dataset.")
    parser.add_argument("--apply", action="store_true", help="Apply changes (default is dry-run).")
    parser.add_argument("--upload-gramps", action="store_true", help="Upload data/*.gramps to GCS.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="Directory containing .gramps files.")
    args = parser.parse_args()

    cfg = load_config()
    mode = "APPLY" if args.apply else "DRY-RUN"
    print(f"=== GCP Setup ({mode}) | project={cfg['project_id']} | region={cfg['region']} ===")
    ensure_bucket(cfg["project_id"], cfg["bucket_name"], cfg["region"], args.apply)
    ensure_dataset(cfg["project_id"], cfg["dataset_id"], cfg["region"], args.apply)
    if args.upload_gramps:
        upload_gramps_files(cfg["project_id"], cfg["bucket_name"], args.data_dir, args.apply)


if __name__ == "__main__":
    main()
