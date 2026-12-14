#!/usr/bin/env python3
"""Optimize and upload genealogy image media to private GCS, recording a BigQuery manifest.

Idempotent and dry-run by default:
  python scripts/upload_media_gcs.py                         # dry-run (direct-ancestors)
  python scripts/upload_media_gcs.py --apply                 # upload direct-ancestor media
  python scripts/upload_media_gcs.py --apply --scope all     # upload all person/event media

Reads GCP_PROJECT_ID, BQ_DATASET, GCS_BUCKET, and optional STAGING_ROOT from `.env`.
Never modifies original files in the Forever Vault or staging directory.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import io
import os
from pathlib import Path

from dotenv import load_dotenv
from google.api_core.exceptions import NotFound
from google.cloud import bigquery, storage
from PIL import Image, ImageOps

MAX_LONG_EDGE = 1600
JPEG_QUALITY = 84

MANIFEST_SCHEMA = [
    bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("media_handle", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("gcs_object", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("width", "INT64"),
    bigquery.SchemaField("height", "INT64"),
    bigquery.SchemaField("byte_size", "INT64"),
    bigquery.SchemaField("uploaded_at", "TIMESTAMP"),
]


def resolve_local_path(src: str | None, staging_root: Path) -> Path | None:
    """Resolve a Gramps `src` media path against the local staging directory."""
    if not src:
        return None
    direct = Path(src)
    if direct.is_file():
        return direct

    norm = src.replace("\\", "/")
    marker = "/staging/"
    idx = norm.lower().find(marker)
    if idx != -1:
        rel = norm[idx + len(marker) :]
        candidate = staging_root / Path(rel)
        if candidate.is_file():
            return candidate
        # Fallback if cloud sync trimmed leading space on filename
        trimmed = candidate.with_name(candidate.name.lstrip())
        if trimmed.is_file():
            return trimmed

    return None


def optimize_image_to_jpeg(path: Path, max_edge: int = MAX_LONG_EDGE, quality: int = JPEG_QUALITY) -> tuple[bytes, int, int]:
    """Open an image, fix EXIF orientation, downscale if needed, and encode as web JPEG."""
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        elif img.mode == "L":
            img = img.convert("RGB")
        img.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
        width, height = img.size
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True, progressive=True)
        return buf.getvalue(), width, height


def fetch_media_candidates(
    bq: bigquery.Client,
    project_id: str,
    dataset_id: str,
    scope: str,
) -> list[dict]:
    where_scope = "AND is_direct_ancestor = TRUE" if scope == "direct-ancestors" else ""
    sql = f"""
    SELECT
        tree_id,
        media_handle,
        ANY_VALUE(src) AS src,
        ANY_VALUE(mime) AS mime
    FROM `{project_id}.{dataset_id}.v_person_media`
    WHERE LOWER(COALESCE(mime, '')) LIKE 'image/%'
      {where_scope}
    GROUP BY tree_id, media_handle
    ORDER BY tree_id, media_handle
    """
    return [dict(row) for row in bq.query(sql).result()]


def fetch_existing_manifest(
    bq: bigquery.Client,
    project_id: str,
    dataset_id: str,
) -> dict[tuple[str, str], dict]:
    table_id = f"{project_id}.{dataset_id}.media_cloud_assets"
    try:
        bq.get_table(table_id)
    except NotFound:
        return {}
    sql = f"""
    SELECT tree_id, media_handle, gcs_object, width, height, byte_size, uploaded_at
    FROM `{table_id}`
    """
    out: dict[tuple[str, str], dict] = {}
    for row in bq.query(sql).result():
        out[(row.tree_id, row.media_handle)] = dict(row)
    return out


def list_existing_gcs_blobs(bucket: storage.Bucket, prefix: str = "media/web/") -> dict[str, int]:
    """Return {blob_name: size_bytes} for existing objects under prefix."""
    return {b.name: int(b.size or 0) for b in bucket.list_blobs(prefix=prefix)}


def write_manifest_table(
    bq: bigquery.Client,
    project_id: str,
    dataset_id: str,
    rows: list[dict],
) -> None:
    table_id = f"{project_id}.{dataset_id}.media_cloud_assets"
    job_config = bigquery.LoadJobConfig(
        schema=MANIFEST_SCHEMA,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
    )
    job = bq.load_table_from_json(rows, table_id, job_config=job_config)
    job.result()


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload EXIF-corrected web JPEGs to private GCS.")
    parser.add_argument("--apply", action="store_true", help="Actually upload files and update BigQuery manifest (default: dry-run).")
    parser.add_argument(
        "--scope",
        choices=("direct-ancestors", "all"),
        default="direct-ancestors",
        help="Which media scope to upload (default: direct-ancestors).",
    )
    parser.add_argument(
        "--staging-root",
        type=Path,
        default=None,
        help="Path to local staging root (default: STAGING_ROOT env or D:\\Genealogy-Vault\\staging).",
    )
    parser.add_argument("--workers", type=int, default=6, help="Parallel optimization/upload workers.")
    parser.add_argument("--limit", type=int, default=0, help="Optional cap for testing (0 = no limit).")
    args = parser.parse_args()

    load_dotenv()
    project_id = os.environ["GCP_PROJECT_ID"]
    dataset_id = os.environ.get("BQ_DATASET", "genealogy")
    bucket_name = os.environ["GCS_BUCKET"]
    staging_root = args.staging_root or Path(os.environ.get("STAGING_ROOT", r"D:\Genealogy-Vault\staging"))

    mode = "APPLY" if args.apply else "DRY-RUN"
    print(f"=== Media GCS Sync ({mode}) | scope={args.scope} | bucket=gs://{bucket_name} ===")

    bq = bigquery.Client(project=project_id)
    gcs = storage.Client(project=project_id)
    bucket = gcs.bucket(bucket_name)

    candidates = fetch_media_candidates(bq, project_id, dataset_id, args.scope)
    if args.limit > 0:
        candidates = candidates[: args.limit]
    print(f"[INFO] Candidate unique images in BigQuery ({args.scope}): {len(candidates):,}")

    existing_blobs = list_existing_gcs_blobs(bucket)
    existing_manifest = fetch_existing_manifest(bq, project_id, dataset_id)
    print(f"[INFO] Existing GCS web images: {len(existing_blobs):,} | Existing manifest rows: {len(existing_manifest):,}")

    to_process: list[tuple[dict, Path, str]] = []
    skipped_existing = 0
    missing_local = 0

    for item in candidates:
        tree_id = item["tree_id"]
        media_handle = item["media_handle"]
        gcs_object = f"media/web/{tree_id}/{media_handle}.jpg"

        if gcs_object in existing_blobs and existing_blobs[gcs_object] > 0 and (tree_id, media_handle) in existing_manifest:
            skipped_existing += 1
            continue

        local_path = resolve_local_path(item.get("src"), staging_root)
        if local_path is None:
            missing_local += 1
            continue
        to_process.append((item, local_path, gcs_object))

    print(
        f"[PLAN] Already synced: {skipped_existing:,} | "
        f"To process/upload: {len(to_process):,} | "
        f"Missing locally: {missing_local:,}"
    )

    if not args.apply:
        sample_bytes = sum(p.stat().st_size for _, p, _ in to_process)
        print(f"[DRY-RUN] Raw source size of pending files: {sample_bytes / (1024 * 1024):.1f} MB (web JPEGs will be significantly smaller).")
        print("[DRY-RUN] Re-run with --apply to optimize, upload to private GCS, and write media_cloud_assets.")
        return

    merged_manifest: dict[tuple[str, str], dict] = {}
    for key, row in existing_manifest.items():
        merged_manifest[key] = {
            "tree_id": row["tree_id"],
            "media_handle": row["media_handle"],
            "gcs_object": row["gcs_object"],
            "width": row["width"],
            "height": row["height"],
            "byte_size": row["byte_size"],
            "uploaded_at": row["uploaded_at"].isoformat() if hasattr(row["uploaded_at"], "isoformat") else str(row["uploaded_at"]),
        }

    uploaded_count = 0
    failed_count = 0
    total_uploaded_bytes = 0

    def process_one(task: tuple[dict, Path, str]) -> dict | None:
        item, local_path, gcs_object = task
        jpeg_bytes, width, height = optimize_image_to_jpeg(local_path)
        blob = bucket.blob(gcs_object)
        blob.cache_control = "private, max-age=3600"
        blob.upload_from_string(jpeg_bytes, content_type="image/jpeg")
        return {
            "tree_id": item["tree_id"],
            "media_handle": item["media_handle"],
            "gcs_object": gcs_object,
            "width": width,
            "height": height,
            "byte_size": len(jpeg_bytes),
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
        }

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(process_one, t): t for t in to_process}
        for i, fut in enumerate(as_completed(futures), start=1):
            task = futures[fut]
            try:
                rec = fut.result()
                if rec:
                    merged_manifest[(rec["tree_id"], rec["media_handle"])] = rec
                    uploaded_count += 1
                    total_uploaded_bytes += rec["byte_size"]
                    if uploaded_count % 50 == 0 or i == len(to_process):
                        print(
                            f"  [OK] {uploaded_count:,}/{len(to_process):,} uploaded "
                            f"({total_uploaded_bytes / (1024 * 1024):.1f} MB web JPEGs)",
                            flush=True,
                        )
            except Exception as exc:
                failed_count += 1
                print(f"  [WARN] Failed {task[0]['tree_id']}/{task[0]['media_handle']}: {exc.__class__.__name__}: {exc}")

    manifest_rows = sorted(merged_manifest.values(), key=lambda r: (r["tree_id"], r["media_handle"]))
    if manifest_rows:
        write_manifest_table(bq, project_id, dataset_id, manifest_rows)
        print(f"[OK] Wrote {len(manifest_rows):,} rows to {project_id}.{dataset_id}.media_cloud_assets")

    print(
        f"=== Done | uploaded={uploaded_count:,} | skipped={skipped_existing:,} | "
        f"failed={failed_count:,} | missing_local={missing_local:,} | "
        f"uploaded_mb={total_uploaded_bytes / (1024 * 1024):.1f} MB ==="
    )


if __name__ == "__main__":
    main()
