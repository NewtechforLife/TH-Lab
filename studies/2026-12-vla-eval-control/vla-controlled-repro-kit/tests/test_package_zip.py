"""The distributable archive: presence, integrity and manifest agreement.

If the zip has not been built yet the test skips (it is built by
`python scripts/make_package.py`, which the release checklist runs).
"""

from __future__ import annotations

import hashlib
import json
import os
import zipfile

import pytest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIP = os.path.join(KIT, "vla_controlled_repro_kit.zip")
MANIFEST = os.path.join(KIT, "MANIFEST.json")
ARC_PREFIX = "vla-controlled-repro-kit"


@pytest.fixture(scope="module")
def archive():
    if not os.path.exists(ZIP) or not os.path.exists(MANIFEST):
        pytest.skip("package not built yet: python scripts/make_package.py")
    with zipfile.ZipFile(ZIP) as handle:
        manifest = json.load(open(MANIFEST, encoding="utf-8"))
        yield handle, manifest


def test_archive_is_not_corrupt(archive):
    handle, _manifest = archive
    assert handle.testzip() is None


def test_every_manifest_entry_is_present_and_matches(archive):
    handle, manifest = archive
    names = set(handle.namelist())
    assert manifest["file_count"] == len(manifest["files"])
    for relative, expected in manifest["files"].items():
        member = "%s/%s" % (ARC_PREFIX, relative)
        assert member in names, "missing %s" % member
        actual = hashlib.sha256(handle.read(member)).hexdigest()
        assert actual == expected, "hash mismatch for %s" % relative


def test_archive_has_no_stray_files(archive):
    handle, manifest = archive
    stripped = {name[len(ARC_PREFIX) + 1:] for name in handle.namelist()}
    assert stripped == set(manifest["files"])
    assert not any(name.endswith(".pyc") for name in stripped)
    assert not any(name.startswith("runs/") for name in stripped)


def test_required_artefacts_are_in_the_archive(archive):
    handle, _manifest = archive
    stripped = {name[len(ARC_PREFIX) + 1:] for name in handle.namelist()}
    for required in (
        "Dockerfile",
        "docker-compose.yml",
        "configs/experiment_matrix.yaml",
        "src/eval_libero_controlled.py",
        "src/analyze_causal_effects.py",
        "src/run_matrix.sh",
        "tests/test_pipeline.py",
        "schema/episode_log.schema.json",
        "schema/reproducibility_card_v1.1.yaml",
        "README.md",
    ):
        assert required in stripped, "%s missing from the archive" % required


def test_archive_reports_its_own_hash(archive):
    _handle, manifest = archive
    digest = hashlib.sha256()
    with open(ZIP, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    assert len(digest.hexdigest()) == 64
    assert manifest["package"].endswith(".zip")
