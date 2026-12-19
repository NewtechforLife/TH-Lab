"""Skeleton tests: required files and README sections."""

from pathlib import Path

STUDY = Path(__file__).resolve().parent.parent


def test_skeleton_files_exist() -> None:
    for name in ("README.md", "README.ko.md", "AUDIT_CHECKLIST.md", "src/check_numbers.py",
                 "manuscript_kr.md", "latex/main.tex", "latex/main.pdf", "latex/refs.bib",
                 "results/ih_results.json", "results/theory_verification.json",
                 "results/bib_verification.json"):
        assert (STUDY / name).is_file(), name


def test_validation_status_and_limitations_sections() -> None:
    en = (STUDY / "README.md").read_text(encoding="utf-8")
    ko = (STUDY / "README.ko.md").read_text(encoding="utf-8")
    assert "Validation status" in en and "Known limitations" in en
    assert "검증 상태" in ko and "알려진 한계" in ko


def test_figures_exist() -> None:
    for i, name in enumerate(("fig1_frontier.png", "fig2_phase.png", "fig3_escalation.png",
                              "fig4_chain.png", "fig5_kkt.png", "fig6_validation.png"), 1):
        p = STUDY / "figures" / name
        assert p.is_file() and p.stat().st_size > 20000, name
        assert (STUDY / "latex" / "figures" / name).read_bytes() == p.read_bytes(), name
