"""Generate and verify SHA-256 checksum manifests for Forever Vault directories."""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import time
from pathlib import Path, PurePosixPath

DEFAULT_MANIFEST = "SHA256SUMS.txt"
CHUNK_SIZE = 1024 * 1024  # 1 MiB
IGNORED_NAMES = {"desktop.ini", "thumbs.db", ".ds_store"}
SAMPLE_LIMIT = 20


def configure_console() -> None:
    """Ensure stdout/stderr handle UTF-8 filenames safely on Windows."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def sha256_file(path: Path) -> str:
    """Return the lowercase hex SHA-256 digest for a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def iter_target_files(
    root: Path,
    skip_manifest_path: Path | None = None,
) -> list[tuple[str, Path]]:
    """Collect (posix_relative_path, full_path) sorted deterministically."""
    resolved_root = root.resolve()
    resolved_skip = skip_manifest_path.resolve() if skip_manifest_path else None
    default_manifest_at_root = (resolved_root / DEFAULT_MANIFEST).resolve()

    collected: list[tuple[str, Path]] = []
    for dirpath, dirnames, filenames in os.walk(resolved_root):
        dirnames.sort()
        for name in filenames:
            if name.lower() in IGNORED_NAMES:
                continue
            full_path = Path(dirpath) / name
            resolved_file = full_path.resolve()
            if resolved_file == default_manifest_at_root:
                continue
            if resolved_skip is not None and resolved_file == resolved_skip:
                continue
            rel_posix = full_path.relative_to(resolved_root).as_posix()
            collected.append((rel_posix, full_path))

    collected.sort(key=lambda item: item[0])
    return collected


def parse_manifest(manifest_path: Path) -> list[tuple[str, str]]:
    """Parse standard sha256sum lines (`<hex>  <posix_rel_path>`) without stripping BOM from filenames."""
    entries: list[tuple[str, str]] = []
    # Read with plain utf-8 (not utf-8-sig, though hex comes first anyway) and preserve filename characters verbatim.
    with manifest_path.open("r", encoding="utf-8") as handle:
        for line_num, raw_line in enumerate(handle, start=1):
            line = raw_line.rstrip("\r\n")
            if not line:
                continue
            parts = line.split("  ", 1)
            if len(parts) != 2 or len(parts[0]) != 64:
                raise ValueError(
                    f"Malformed manifest line {line_num} in {manifest_path}: expected '<64-hex>  <path>'"
                )
            entries.append((parts[0].lower(), parts[1]))
    return entries


def cmd_generate(target_dir: Path, output_path: Path | None) -> int:
    """Compute SHA-256 digests for all files under target_dir and write a manifest."""
    if not target_dir.is_dir():
        print(f"Error: target directory not found: {target_dir}", file=sys.stderr)
        return 1

    manifest_path = output_path if output_path is not None else target_dir / DEFAULT_MANIFEST
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    started = time.monotonic()
    files = iter_target_files(target_dir, skip_manifest_path=manifest_path)

    total_bytes = 0
    lines: list[str] = []
    for rel_posix, full_path in files:
        total_bytes += full_path.stat().st_size
        digest = sha256_file(full_path)
        lines.append(f"{digest}  {rel_posix}\n")

    # Write LF-normalized UTF-8 without BOM.
    with manifest_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.writelines(lines)

    elapsed = time.monotonic() - started
    total_mb = total_bytes / (1024 * 1024)
    total_gb = total_bytes / (1024 * 1024 * 1024)
    print(f"Manifest generated: {manifest_path}")
    print(f"Files hashed: {len(files)} | Total size: {total_mb:.2f} MB ({total_gb:.2f} GB) | Elapsed: {elapsed:.2f}s")
    return 0


def cloud_trimmed_rel(rel_posix: str) -> str:
    """Return rel_posix with leading spaces or UTF-8 BOM stripped from the filename."""
    posix_path = PurePosixPath(rel_posix)
    trimmed_name = posix_path.name.lstrip(" \ufeff")
    if posix_path.parent == PurePosixPath("."):
        return trimmed_name
    return (posix_path.parent / trimmed_name).as_posix()


def cmd_verify(
    target_dir: Path,
    manifest_path: Path | None,
    allow_cloud_trimmed: bool = False,
) -> int:
    """Verify target_dir contents against a SHA-256 manifest."""
    if not target_dir.is_dir():
        print(f"Error: target directory not found: {target_dir}", file=sys.stderr)
        return 1

    resolved_manifest = manifest_path if manifest_path is not None else target_dir / DEFAULT_MANIFEST
    if not resolved_manifest.is_file():
        print(f"Error: manifest file not found: {resolved_manifest}", file=sys.stderr)
        return 1

    started = time.monotonic()
    expected_entries = parse_manifest(resolved_manifest)
    actual_files = iter_target_files(target_dir, skip_manifest_path=resolved_manifest)
    actual_map = dict(actual_files)

    ok_count = 0
    trimmed_ok_count = 0
    mismatched: list[str] = []
    missing: list[str] = []
    matched_actual: set[str] = set()

    for expected_hex, rel_posix in expected_entries:
        full_path = actual_map.get(rel_posix)
        if full_path is not None and full_path.is_file():
            matched_actual.add(rel_posix)
            if sha256_file(full_path) == expected_hex:
                ok_count += 1
            else:
                mismatched.append(rel_posix)
            continue

        if allow_cloud_trimmed:
            trimmed_rel = cloud_trimmed_rel(rel_posix)
            alt_path = (
                actual_map.get(trimmed_rel)
                if trimmed_rel != rel_posix and trimmed_rel not in matched_actual
                else None
            )
            if alt_path is not None and alt_path.is_file():
                matched_actual.add(trimmed_rel)
                if sha256_file(alt_path) == expected_hex:
                    trimmed_ok_count += 1
                else:
                    mismatched.append(f"{rel_posix} (cloud-trimmed: {trimmed_rel})")
                continue

        missing.append(rel_posix)

    extra = [rel for rel in actual_map if rel not in matched_actual]
    elapsed = time.monotonic() - started

    print(f"Verified target: {target_dir}")
    print(f"Using manifest:  {resolved_manifest}")
    trimmed_part = f" | Trimmed-OK: {trimmed_ok_count}" if (allow_cloud_trimmed or trimmed_ok_count) else ""
    print(
        f"Checked: {len(expected_entries)} | OK: {ok_count}{trimmed_part} | "
        f"Mismatched: {len(mismatched)} | Missing: {len(missing)} | "
        f"Extra: {len(extra)} | Elapsed: {elapsed:.2f}s"
    )

    for label, items in (("Mismatched", mismatched), ("Missing", missing), ("Extra", extra)):
        if items:
            print(f"{label} sample (up to {SAMPLE_LIMIT}):")
            for rel in items[:SAMPLE_LIMIT]:
                print(f"  - {rel}")

    return 0 if not (mismatched or missing or extra) else 1


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Generate and verify SHA-256 checksum manifests for Forever Vault directories."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    gen_parser = subparsers.add_parser("generate", help="Generate SHA256SUMS.txt for a directory.")
    gen_parser.add_argument("target_dir", type=Path, help="Directory to hash recursively.")
    gen_parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help=f"Output manifest path (default: <target_dir>/{DEFAULT_MANIFEST}).",
    )

    ver_parser = subparsers.add_parser("verify", help="Verify a directory against a SHA256SUMS.txt manifest.")
    ver_parser.add_argument("target_dir", type=Path, help="Directory to verify recursively.")
    ver_parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help=f"Manifest path (default: <target_dir>/{DEFAULT_MANIFEST}).",
    )
    ver_parser.add_argument(
        "--allow-cloud-trimmed",
        action="store_true",
        help="Match files whose leading spaces or UTF-8 BOM were stripped by cloud sync (still requires exact SHA-256).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    configure_console()
    args = build_parser().parse_args(argv)
    if args.command == "generate":
        return cmd_generate(args.target_dir, args.output)
    return cmd_verify(args.target_dir, args.manifest, allow_cloud_trimmed=args.allow_cloud_trimmed)


if __name__ == "__main__":
    raise SystemExit(main())
