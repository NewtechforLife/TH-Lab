"""Build the submission archive vla_chunk_latency_r3_package.zip.

The archive holds one top-level folder with the sources, the generated
tables/macros, the results, the figures, the LaTeX sources and the compiled PDF.
Caches, checkpoints and the archive itself are excluded.

Usage:  python3 src/package.py
"""

from __future__ import annotations

import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOP = "vla-chunk-latency-r3"
OUT = os.path.join(ROOT, "vla_chunk_latency_r3_package.zip")

FILES = [
    "README.md",
    "manuscript_r3.md",
    "literature_params.csv",
    "results/r3_results.json",
    "results/r3_results.csv",
    "results/params.json",
    "results/macro_claims.json",
    "src/arm_dynamics.py",
    "src/sim_core.py",
    "src/theory.py",
    "src/run_experiments.py",
    "src/make_figures.py",
    "src/build_tables.py",
    "src/check_numbers.py",
    "src/package.py",
    "tests/test_sim.py",
    "tests/test_arm.py",
    "figures/fig1_phase_diagram.pdf",
    "figures/fig1_phase_diagram.png",
    "figures/fig2_tradeoff.pdf",
    "figures/fig2_tradeoff.png",
    "figures/fig3_behaviour.pdf",
    "figures/fig3_behaviour.png",
    "figures/fig4_boundary.pdf",
    "figures/fig4_boundary.png",
    "figures/fig5_arm.pdf",
    "figures/fig5_arm.png",
    "latex/main.tex",
    "latex/main.pdf",
    "latex/macros.tex",
    "latex/refs.bib",
    "latex/figures/fig1_phase_diagram.pdf",
    "latex/figures/fig2_tradeoff.pdf",
    "latex/figures/fig3_behaviour.pdf",
    "latex/figures/fig4_boundary.pdf",
    "latex/figures/fig5_arm.pdf",
    "latex/tables/tab_params.tex",
    "latex/tables/tab_theory.tex",
    "latex/tables/tab_success.tex",
    "latex/tables/tab_cells.tex",
    "latex/tables/tab_arm.tex",
    "latex/tables/tab_armabl.tex",
    "latex/tables/tab_threshold.tex",
    "latex/tables/tab_audit.tex",
]


def main() -> int:
    missing = [f for f in FILES if not os.path.exists(os.path.join(ROOT, f))]
    if missing:
        print("missing files, nothing written:", missing)
        return 1
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for f in FILES:
            z.write(os.path.join(ROOT, f), f"{TOP}/{f}")
    size = os.path.getsize(OUT)
    print(f"wrote {os.path.basename(OUT)} ({len(FILES)} files, {size / 1024:.0f} KiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
