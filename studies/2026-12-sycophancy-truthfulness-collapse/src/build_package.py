"""Build the public package ZIP sycophancy_truthfulness_package.zip.

The ZIP has a single top-level prefix folder, a sorted file list, fixed
timestamps and excludes caches, logs and the handover write-back folder.  Every
entry's bytes equal the corresponding file in the study folder; the script
verifies this and zipfile.testzip() before finishing.

Note (m9): fixing the timestamps makes the archive itself deterministic for a
given set of files, and the merged results JSON is byte-reproducible, but the
per-condition part files include wall-clock ``runtime_s``; re-running the
experiments therefore changes those part files and hence the ZIP bytes.

Usage: python3 src/build_package.py
"""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREFIX = "sycophancy-truthfulness-collapse"
ZIP_PATH = ROOT / "sycophancy_truthfulness_package.zip"

INCLUDE_DIRS = ["figures", "latex", "src", "tests", "results"]
INCLUDE_TOP = ["README.md", "README.ko.md", "AUDIT_CHECKLIST.md", "manuscript_kr.md",
               "requirements.txt", "independent_verification_report.md"]
EXCLUDE_PARTS = {"__pycache__", ".pytest_cache", "_scratch", "writeback"}
EXCLUDE_SUFFIX = {".pyc", ".log", ".aux", ".out", ".blg", ".bbl", ".toc", ".fls",
                  ".fdb_latexmk", ".synctex.gz"}
EXCLUDE_NAME = {".gitkeep", ".DS_Store"}


def collect() -> list[Path]:
    files = []
    for name in INCLUDE_TOP:
        p = ROOT / name
        if p.is_file():
            files.append(p)
    for d in INCLUDE_DIRS:
        base = ROOT / d
        for dp, dns, fns in os.walk(base):
            dns[:] = sorted(x for x in dns if x not in EXCLUDE_PARTS)
            for fn in sorted(fns):
                if fn in EXCLUDE_NAME or any(fn.endswith(s) for s in EXCLUDE_SUFFIX):
                    continue
                files.append(Path(dp) / fn)
    return sorted(files, key=lambda p: p.relative_to(ROOT).as_posix())


def main() -> None:
    files = collect()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for p in files:
            rel = p.relative_to(ROOT).as_posix()
            info = zipfile.ZipInfo(f"{PREFIX}/{rel}", date_time=(2026, 12, 16, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, p.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(ZIP_PATH) as z:
        assert z.testzip() is None, "corrupt zip"
        names = z.namelist()
        assert names == sorted(names), "zip entries not sorted"
        for p in files:
            rel = p.relative_to(ROOT).as_posix()
            assert z.read(f"{PREFIX}/{rel}") == p.read_bytes(), rel
        for n in names:
            assert "__pycache__" not in n and ".pytest_cache" not in n, n
    print(f"wrote {ZIP_PATH.name}: {len(files)} files, "
          f"{ZIP_PATH.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
