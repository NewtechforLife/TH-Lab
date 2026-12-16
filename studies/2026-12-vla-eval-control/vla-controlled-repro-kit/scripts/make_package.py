#!/usr/bin/env python3
"""Build vla_controlled_repro_kit.zip + MANIFEST.json and verify the archive.

    python scripts/make_package.py            # build and verify
    python scripts/make_package.py --verify    # verify an existing zip only

The archive is deterministic (sorted entries, fixed timestamps) so that the
sha256 in MANIFEST.json is a stable fingerprint of the kit: if two people build the
same tree they get the same hash, and any later edit shows up as a mismatch.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import zipfile
from typing import Dict, List, Tuple

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARC_PREFIX = "vla-controlled-repro-kit"
ZIP_NAME = "vla_controlled_repro_kit.zip"
MANIFEST_NAME = "MANIFEST.json"
FIXED_TIME = (2026, 12, 15, 0, 0, 0)

EXCLUDE_DIRS = {"runs", "__pycache__", ".pytest_cache", ".git", "analysis", ".mypy_cache"}
EXCLUDE_FILES = {ZIP_NAME, MANIFEST_NAME, ".DS_Store"}
EXCLUDE_SUFFIXES = (".pyc", ".pyo")

REQUIRED = [
    "README.md",
    "Dockerfile",
    "docker-compose.yml",
    "Makefile",
    "requirements-analysis.txt",
    "configs/experiment_matrix.yaml",
    "src/eval_libero_controlled.py",
    "src/analyze_causal_effects.py",
    "src/run_matrix.sh",
    "src/reprokit/__init__.py",
    "src/reprokit/matrix.py",
    "src/reprokit/schema.py",
    "src/reprokit/preprocess.py",
    "src/reprokit/backends.py",
    "src/reprokit/runner.py",
    "src/reprokit/card.py",
    "src/reprokit/stats.py",
    "src/reprokit/report.py",
    "src/reprokit/fingerprint.py",
    "scripts/check_env.py",
    "scripts/make_package.py",
    "schema/episode_log.schema.json",
    "schema/reproducibility_card_v1.1.yaml",
    "tests/conftest.py",
    "tests/test_pipeline.py",
    "tests/test_matrix.py",
    "tests/test_stats.py",
    "tests/test_package_zip.py",
]


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect() -> List[Tuple[str, str]]:
    entries: List[Tuple[str, str]] = []
    for dirpath, dirnames, filenames in os.walk(KIT_ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDE_DIRS)
        for name in sorted(filenames):
            if name in EXCLUDE_FILES or name.endswith(EXCLUDE_SUFFIXES):
                continue
            absolute = os.path.join(dirpath, name)
            relative = os.path.relpath(absolute, KIT_ROOT).replace(os.sep, "/")
            if relative.startswith("runs/") or relative.startswith("analysis/"):
                continue
            entries.append((relative, absolute))
    return sorted(entries, key=lambda item: item[0])


def build() -> Dict[str, object]:
    missing = [name for name in REQUIRED if not os.path.exists(os.path.join(KIT_ROOT, name))]
    if missing:
        raise SystemExit("missing required artefact(s): %s" % missing)

    entries = collect()
    zip_path = os.path.join(KIT_ROOT, ZIP_NAME)
    manifest_path = os.path.join(KIT_ROOT, MANIFEST_NAME)

    hashes: Dict[str, str] = {}
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for relative, absolute in entries:
            info = zipfile.ZipInfo("%s/%s" % (ARC_PREFIX, relative), date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o644 & 0xFFFF) << 16
            with open(absolute, "rb") as handle:
                payload = handle.read()
            archive.writestr(info, payload)
            hashes[relative] = hashlib.sha256(payload).hexdigest()

    manifest = {
        "package": ZIP_NAME,
        "generated": "2026-12-15",
        "generator": "scripts/make_package.py",
        "file_count": len(entries),
        "total_bytes": sum(os.path.getsize(absolute) for _relative, absolute in entries),
        "files": hashes,
    }
    with open(manifest_path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    result = verify(zip_path, manifest_path)
    print("built %s" % zip_path)
    print("  files            : %d" % result["file_count"])
    print("  uncompressed     : %.1f KiB" % (result["total_bytes"] / 1024.0))
    print("  zip size         : %.1f KiB" % (os.path.getsize(zip_path) / 1024.0))
    print("  zip sha256       : %s" % result["zip_sha256"])
    print("  archive test     : %s" % ("ok" if result["archive_ok"] else "FAILED"))
    print("  manifest match   : %s" % ("ok" if result["hashes_match"] else "FAILED"))
    if result["problems"]:
        for problem in result["problems"]:
            print("  - %s" % problem)
        raise SystemExit(1)
    return result


def verify(zip_path: str, manifest_path: str) -> Dict[str, object]:
    problems: List[str] = []
    with open(manifest_path, encoding="utf-8") as handle:
        manifest = json.load(handle)

    hashes_ok = True
    with zipfile.ZipFile(zip_path) as archive:
        bad = archive.testzip()
        archive_ok = bad is None
        if bad is not None:
            problems.append("corrupt member: %s" % bad)
        names = {name[len(ARC_PREFIX) + 1:] for name in archive.namelist()}
        for relative, expected in manifest["files"].items():
            if relative not in names:
                problems.append("missing from zip: %s" % relative)
                hashes_ok = False
                continue
            actual = hashlib.sha256(archive.read("%s/%s" % (ARC_PREFIX, relative))).hexdigest()
            if actual != expected:
                problems.append("hash mismatch: %s" % relative)
                hashes_ok = False
        extra = names - set(manifest["files"])
        if extra:
            problems.append("in zip but not in manifest: %s" % sorted(extra))

    on_disk = {relative for relative, _absolute in collect()}
    for relative in on_disk - set(manifest["files"]):
        problems.append("on disk but not in manifest (rebuild): %s" % relative)

    return {
        "file_count": manifest["file_count"],
        "total_bytes": manifest["total_bytes"],
        "zip_sha256": sha256_file(zip_path),
        "archive_ok": archive_ok,
        "hashes_match": hashes_ok,
        "problems": problems,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="verify the existing zip without rebuilding")
    args = parser.parse_args(argv)

    zip_path = os.path.join(KIT_ROOT, ZIP_NAME)
    manifest_path = os.path.join(KIT_ROOT, MANIFEST_NAME)
    if args.verify:
        result = verify(zip_path, manifest_path)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if not result["problems"] else 1
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main())
