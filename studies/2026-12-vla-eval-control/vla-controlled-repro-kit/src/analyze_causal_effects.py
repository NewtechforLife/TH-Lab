#!/usr/bin/env python3
"""Analysis of a controlled reproduction run: main effects, paired tests, LaTeX tables.

    python src/analyze_causal_effects.py runs/<run_id>
    python src/analyze_causal_effects.py runs/<run_id> --recalibrate

Reads every episodes/*.jsonl under the run directory, computes per-cell rates with
Wilson intervals, matched (one-factor-at-a-time) comparisons with McNemar on paired
episodes, task-cluster bootstrap intervals, logistic and linear-probability effect
sizes, and the minimum detectable difference for the sample.  Writes CSV, a Markdown
report and LaTeX tables that can be \\input into the paper as-is.

It also refuses to quietly treat synthetic (mock) records as measurements: they are
analysed, but every output is stamped SYNTHETIC.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import sys
from typing import Any, Dict, List, Optional, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reprokit import matrix as matrix_module  # noqa: E402
from reprokit import report as report_module  # noqa: E402
from reprokit import schema  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Causal analysis of a controlled LIBERO reproduction run",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("run", help="run directory (or a single .jsonl file)")
    parser.add_argument("--matrix", default=None, help="matrix yaml, for reference levels and the validation cell")
    parser.add_argument("--out", default=None, help="analysis output dir (default: <run>/analysis)")
    parser.add_argument("--title", default=None, help="report title")
    parser.add_argument("--recalibrate", action="store_true",
                        help="compare measured seconds/episode with the matrix cost model")
    parser.add_argument("--include-errors", action="store_true", help="count error episodes as failures")
    parser.add_argument("--json", action="store_true", help="print the summary JSON to stdout")
    parser.add_argument("--quiet", action="store_true")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    run_root = args.run
    if not os.path.exists(run_root):
        print("run directory not found: %s" % run_root, file=sys.stderr)
        return 2

    out_dir = args.out or os.path.join(run_root, "analysis")
    os.makedirs(out_dir, exist_ok=True)
    tables_dir = os.path.join(out_dir, "tables")
    os.makedirs(tables_dir, exist_ok=True)

    records = schema.load_run(run_root)
    if not records:
        print("no episode records under %s" % run_root, file=sys.stderr)
        return 2

    if args.include_errors:
        for record in records:
            if record.get("status") == "error":
                record["success"] = False
                record["status"] = "ok"

    problems = schema.validate_records(records)
    if problems:
        print("schema problems in %d record(s), first 5:" % len(problems), file=sys.stderr)
        for problem in problems[:5]:
            print("  - %s" % problem, file=sys.stderr)

    matrix = None
    reference_levels: Dict[str, Any] = {}
    validation = None
    anchor_cell = None
    suite_defaults: Dict[str, int] = {}
    exclude_cells: List[str] = []
    try:
        matrix = matrix_module.load(args.matrix)
        reference_levels = {
            factor: spec.get("reference")
            for factor, spec in matrix["factors"].items()
        }
        suite_defaults = {
            name: int(spec["default_max_steps"])
            for name, spec in matrix["libero"]["suites"].items()
        }
        core = matrix.get("core_ablation") or {}
        validation = core.get("validation") or None
        anchor_cell = core.get("anchor")
        # validation cells sit outside the factor design; they must not enter comparisons
        exclude_cells = [c["id"] for c in core.get("cells", []) if c.get("role") == "validation"]
    except Exception as error:
        if not args.quiet:
            print("note: matrix not used (%s); reference levels unknown" % error, file=sys.stderr)
        matrix = None

    grouped = report_module.group_records(records)
    analysis = report_module.summarise(
        grouped, reference_levels, anchor_cell,
        suite_defaults=suite_defaults, exclude_cells=exclude_cells,
    )
    cells = analysis["cells"]
    comparisons = analysis["comparisons"]
    main_effects = analysis["main_effects"]
    synthetic = all(cell["synthetic"] for cell in cells) if cells else False
    mixed = any(cell["synthetic"] for cell in cells) and not synthetic

    mde_rows = report_module.mde_table()
    required_rows = report_module.required_samples()

    run_id = records[0].get("run_id", os.path.basename(os.path.abspath(run_root)))
    grid = records[0].get("grid", "custom")

    # ---------------------------------------------------------------- CSV
    report_module.write_csv(os.path.join(out_dir, "cells.csv"), cells)
    report_module.write_csv(os.path.join(out_dir, "comparisons.csv"), comparisons)
    report_module.write_csv(os.path.join(out_dir, "main_effects.csv"), main_effects)
    report_module.write_csv(os.path.join(out_dir, "mde.csv"), mde_rows)

    # ---------------------------------------------------------------- LaTeX
    tables = {
        "from_run_cells.tex": report_module.latex_cell_table(cells),
        "from_run_main_effects.tex": report_module.latex_main_effects(main_effects),
        "from_run_pairwise.tex": report_module.latex_pairwise(comparisons),
        "from_run_mde.tex": report_module.latex_mde(mde_rows),
    }
    for name, content in tables.items():
        with open(os.path.join(tables_dir, name), "w", encoding="utf-8") as handle:
            handle.write(content)
    with open(os.path.join(tables_dir, "causal_tables.tex"), "w", encoding="utf-8") as handle:
        handle.write(report_module.latex_bundle())

    # ---------------------------------------------------------------- validation check
    validation_result = None
    if synthetic and validation:
        validation_result = {
            "cell": validation[0].get("cell") if isinstance(validation, list) else validation.get("cell"),
            "skipped": True,
            "reason": "synthetic run (mock backend): the reproduction check is only meaningful on real weights",
        }
    elif validation:
        for entry in validation if isinstance(validation, list) else [validation]:
            candidate = entry.get("cell")
            row = next((c for c in cells if c["cell_id"] == candidate), None)
            if row is None:
                continue
            official = float(entry.get("official_value_pct"))
            tolerance = float(entry.get("tolerance_pp", 3.0))
            delta = row["rate_pct"] - official
            validation_result = {
                "cell": candidate,
                "measured_pct": row["rate_pct"],
                "official_pct": official,
                "delta_pp": round(delta, 2),
                "tolerance_pp": tolerance,
                "passed": abs(delta) <= tolerance,
                "interpretation": entry.get("interpretation"),
            }
            break

    # ---------------------------------------------------------------- recalibration
    recalibration = None
    if args.recalibrate and matrix is not None:
        recalibration = []
        for cell in cells:
            model = matrix["models"].get(cell["model"])
            if not model or cell["wall_ms_mean"] is None:
                continue
            estimate = matrix_module.estimate_cell(
                matrix_module.Cell(
                    id=cell["cell_id"], model=cell["model"], suite=cell["suite"],
                    episodes_per_task=cell["episodes_per_task"], max_steps=cell["max_steps"],
                    preprocess=cell["preprocess"], mujoco_version=cell["mujoco_version"],
                    seed=cell["seed"],
                ),
                matrix,
            )
            measured_s = cell["wall_ms_mean"] / 1000.0
            recalibration.append(
                {
                    "cell": cell["cell_id"],
                    "measured_s_per_episode": round(measured_s, 2),
                    "estimated_s_per_episode": estimate["s_per_episode"],
                    "ratio": round(measured_s / estimate["s_per_episode"], 3) if estimate["s_per_episode"] else None,
                }
            )

    # ---------------------------------------------------------------- summary.json
    summary = {
        "run_id": run_id,
        "grid": grid,
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "n_cells": len(cells),
        "n_episodes": sum(cell["n"] for cell in cells),
        "k": sum(cell["k"] for cell in cells),
        "synthetic": synthetic,
        "mixed_synthetic_and_measured": mixed,
        "cells": cells,
        "main_effects": main_effects,
        "comparisons": comparisons,
        "mde": mde_rows,
        "required_samples": required_rows,
        "validation": validation_result,
        "recalibration": recalibration,
        "schema_problems": problems[:50],
    }
    schema.write_json(os.path.join(out_dir, "summary.json"), summary)

    markdown = render_report(
        run_id=run_id,
        grid=grid,
        cells=cells,
        main_effects=main_effects,
        comparisons=comparisons,
        mde_rows=mde_rows,
        validation=validation_result,
        recalibration=recalibration,
        synthetic=synthetic,
        title=args.title,
    )
    with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as handle:
        handle.write(markdown)

    if args.json:
        print(json.dumps({key: summary[key] for key in
                          ("run_id", "n_cells", "n_episodes", "synthetic", "main_effects",
                           "validation")}, ensure_ascii=False, indent=2))
    if not args.quiet:
        print("analysis written to %s" % os.path.abspath(out_dir))
        print("  summary.json, cells.csv, comparisons.csv, main_effects.csv, mde.csv")
        print("  tables/*.tex (causal_tables.tex is the entry point)")
        print("  report.md")
        if synthetic:
            print("\n*** SYNTHETIC DATA: these numbers come from the mock backend and are not measurements ***")
        if validation_result and validation_result.get("skipped"):
            print("\nvalidation cell %s: skipped (%s)" % (validation_result["cell"], validation_result["reason"]))
        elif validation_result:
            print("\nvalidation cell %s: measured %.2f%% vs official %.2f%% (delta %+.2f pp, tolerance %.1f) -> %s"
                  % (validation_result["cell"], validation_result["measured_pct"],
                     validation_result["official_pct"], validation_result["delta_pp"],
                     validation_result["tolerance_pp"], "PASS" if validation_result["passed"] else "FAIL"))
    return 0


# --------------------------------------------------------------------------- markdown


def _md_table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join("" if value is None else str(value) for value in row) + " |")
    return "\n".join(lines)


def _num(value: Any, digits: int = 1) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        if value != value:
            return "—"
        return ("%." + str(digits) + "f") % value
    return str(value)


def render_report(
    *,
    run_id: str,
    grid: str,
    cells: Sequence[Dict[str, Any]],
    main_effects: Sequence[Dict[str, Any]],
    comparisons: Sequence[Dict[str, Any]],
    mde_rows: Sequence[Dict[str, Any]],
    validation: Optional[Dict[str, Any]],
    recalibration: Optional[Sequence[Dict[str, Any]]],
    synthetic: bool,
    title: Optional[str] = None,
) -> str:
    lines: List[str] = []
    lines.append("# %s" % (title or "통제 재현 실험 분석 — LIBERO 프로토콜 민감도"))
    lines.append("")
    lines.append("- run: `%s` (grid `%s`)" % (run_id, grid))
    lines.append("- cells: %d, episodes: %d" % (len(cells), sum(cell["n"] for cell in cells)))
    lines.append("- generated by `src/analyze_causal_effects.py`")
    if synthetic:
        lines.append("")
        lines.append(
            "> **SYNTHETIC DATA.** 이 실행은 `mock` 백엔드로 파이프라인을 검증한 것이다. "
            "수치는 증거가 아니며 논문에 인용할 수 없다."
        )
    lines.append("")

    if validation:
        lines.append("## 재현 충실도 점검")
        lines.append("")
        if validation.get("skipped"):
            lines.append(
                "- 셀 `%s`: **생략** — %s" % (validation.get("cell"), validation.get("reason"))
            )
        else:
            lines.append(
                "- 셀 `%s`: 측정 **%.2f%%**, 공식 보고 **%.2f%%**, 차이 **%+.2f pp** (허용 ±%.1f) → **%s**"
                % (validation["cell"], validation["measured_pct"], validation["official_pct"],
                   validation["delta_pp"], validation["tolerance_pp"], "통과" if validation["passed"] else "실패")
            )
            if validation.get("interpretation"):
                lines.append("- %s" % validation["interpretation"])
        lines.append("")

    lines.append("## 1. 셀별 결과")
    lines.append("")
    lines.append(
        _md_table(
            ["cell", "model", "suite", "E/task", "steps", "prep", "mujoco", "seed", "k/n", "%", "Wilson 95%", "MDE pp"],
            [
                [
                    cell["cell_id"], cell["model"], report_module.suite_label(cell["suite"]),
                    cell["episodes_per_task"], cell["max_steps"],
                    "pad" if cell["preprocess"] == "resize_with_pad" else "crop",
                    cell["mujoco_version"], cell["seed"], "%d/%d" % (cell["k"], cell["n"]),
                    _num(cell["rate_pct"]), "[%s, %s]" % (_num(cell["wilson_lo"]), _num(cell["wilson_hi"])),
                    _num(cell["mde_pp"]),
                ]
                for cell in cells
            ],
        )
    )
    lines.append("")

    lines.append("## 2. 요인별 주효과 (한 요인만 바꾼 짝지은 비교의 평균)")
    lines.append("")
    if main_effects:
        lines.append(
            _md_table(
                ["요인", "수준", "기준", "비교 수", "Δpp 평균", "범위", "최소 McNemar p", "판정"],
                [
                    [
                        row["factor"], row["level"], row["ref_level"], row["n_comparisons"],
                        _num(row["mean_delta_pp"]), "[%s, %s]" % (_num(row["min_delta_pp"]), _num(row["max_delta_pp"])),
                        _num(row["min_mcnemar_p"], 4),
                        {"positive": "유의(양)", "negative": "유의(음)", "mixed": "혼재",
                         "ns": "유의하지 않음"}.get(row["verdict"], "판정 불가"),
                    ]
                    for row in main_effects
                ],
            )
        )
    else:
        lines.append("짝지은 비교가 성립하는 셀 쌍이 없다. (한 요인만 다른 두 셀이 필요하다)")
    lines.append("")

    lines.append("## 3. 셀 간 짝지은 비교 (McNemar + 과제 군집 부트스트랩)")
    lines.append("")
    if comparisons:
        lines.append(
            _md_table(
                ["요인", "기준 셀", "셀", "n쌍", "기준%", "셀%", "Δpp", "95% CI(과제)", "b/c", "검정 p", "LPM pp (p)"],
                [
                    [
                        row["factor"], row["ref_cell"], row["cell"], row["n_pairs"],
                        _num(row["rate_ref_pct"]), _num(row["rate_pct"]), _num(row["delta_pp"]),
                        "[%s, %s]" % (_num(row["ci_lo"]), _num(row["ci_hi"])),
                        ("%s/%s" % (_num(row["mcnemar_b"]), _num(row["mcnemar_c"]))
                         if row.get("mcnemar_b") is not None else "—"),
                        "%s %s" % ("McNemar" if row.get("test") == "mcnemar_exact" else "z",
                                    _num(row["mcnemar_p"], 4)),
                        "%s (%s)" % (_num(row["lpm_pp"]), _num(row["lpm_p"], 3)),
                    ]
                    for row in comparisons
                ],
            )
        )
    else:
        lines.append("비교 가능한 셀 쌍이 없다.")
    lines.append("")

    lines.append("## 4. 이 표본이 검출할 수 있는 최소 차이")
    lines.append("")
    lines.append(_md_table(["총 에피소드", "태스크당", "MDE pp"], [
        [row["total_episodes"], row["per_task"], _num(row["mde_pp"])] for row in mde_rows
    ]))
    lines.append("")

    if recalibration:
        lines.append("## 5. 비용 모델 재보정 (추정 vs 실측)")
        lines.append("")
        lines.append(_md_table(["cell", "실측 s/ep", "추정 s/ep", "실측/추정"], [
            [row["cell"], _num(row["measured_s_per_episode"], 2), _num(row["estimated_s_per_episode"], 2),
             _num(row["ratio"], 3)] for row in recalibration
        ]))
        lines.append("")

    lines.append("## 읽는 법과 한계")
    lines.append("")
    lines.append(
        "1. **주효과는 '한 요인만 다른 두 셀'의 평균**이다. 설계가 직교가 아니면 주변 평균(marginal mean)은 "
        "요인을 섞으므로 쓰지 않았다."
    )
    lines.append(
        "2. **McNemar p는 같은 (태스크, 초기 상태, 시드)에서 갈린 쌍만** 센다. 시드 요인은 쌍짓기가 성립하지 않아 "
        "`test=two_proportion_z`(비짝지음)로 계산하고 b/c는 비운다."
    )
    lines.append(
        "3. **부트스트랩 CI는 태스크를 군집으로 재표집**한다. 에피소드를 독립으로 보는 이항 구간은 이 설계에서 "
        "과소평가된다(R1 §4.2)."
    )
    lines.append(
        "4. **MDE보다 작은 차이는 판정할 수 없다.** 표의 Δpp가 MDE 미만이면 '차이 없음'이 아니라 '이 표본으로는 모름'이다."
    )
    lines.append(
        "5. 이 분석은 **인과 해석의 범위를 넘지 않는다**: 요인은 무작위 배정이 아니라 셀 설계로 고정했으므로, "
        "측정된 Δ는 '이 체크포인트·이 suite·이 조건에서 프로토콜을 바꿨을 때의 차이'다."
    )
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
