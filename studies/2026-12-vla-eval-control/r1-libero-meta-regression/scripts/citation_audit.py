"""인용 정확도·출처 감사 (전 후보 논문 대상, 자동).

A. 내부 산술 일관성: 4-suite LIBERO 표에서 'Average' 열 값과 4 suite 평균의 차이.
B. 출처 추적(provenance): 다른 논문이 인용한 표준 모델(π0, π0.5, π0-FAST, Octo, OpenVLA,
   OpenVLA-OFT, GR00T-N1, SmolVLA, SpatialVLA)의 LIBERO 4-suite 값이 1차 출처와 일치하는지.
   - 1차 출처 값은 이 감사에서 직접 확인한 값만 사용한다(아래 CANON).
   - 1차 논문에 LIBERO 표가 없는 모델(π0, π0.5, GR00T-N1)은 '1차 출처 없음'으로 따로 집계한다.

산출물: sources/citation_audit.json
"""
import json, re, statistics
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "sources"
SUITE = ["spatial", "object", "goal", "long"]
NUM = re.compile(r"-?\d+(?:\.\d+)?")

# 1차 출처에서 직접 확인한 값 (research/vla-reproducibility-audit-r1.md 및 이번 감사)
CANON = {
    "pi0":        {"vals": (96.8, 98.8, 95.8, 85.2), "primary": "openpi examples/libero/README.md @231a1cf7ca (repo, not the pi0 paper)", "in_paper": False},
    "pi0.5":      {"vals": (98.8, 98.2, 98.0, 92.4), "primary": "openpi examples/libero/README.md (current) (repo, not the pi0.5 paper)", "in_paper": False},
    "pi0fast":    {"vals": (96.4, 96.8, 88.6, 60.2), "primary": "openpi examples/libero/README.md @231a1cf7ca (repo, not the FAST paper)", "in_paper": False},
    "octo":       {"vals": (78.9, 85.7, 84.6, 51.1), "primary": "OpenVLA paper Table 12 (Octo re-evaluated; Octo paper reports no LIBERO)", "in_paper": False},
    "openvla":    {"vals": (84.7, 88.4, 79.2, 53.7), "primary": "OpenVLA paper Table 12", "in_paper": True},
    "openvla_oft": {"vals": (97.6, 98.4, 97.9, 94.5), "primary": "OpenVLA-OFT paper (per-suite ckpt)", "in_paper": True},
    "groot_n1":   {"vals": (94.4, 97.6, 93.0, 90.6), "primary": "Isaac-GR00T examples/LIBERO/README.md (repo; GR00T N1 paper has no LIBERO table)", "in_paper": False},
    "smolvla":    {"vals": (90.0, 96.0, 92.0, 71.0), "primary": "SmolVLA paper Table 2", "in_paper": True},
    "spatialvla": {"vals": (88.2, 89.9, 78.6, 55.5), "primary": "SpatialVLA paper (values as cited by BitVLA/F1; not re-verified here)", "in_paper": True},
}

P0 = r"(?:π|\\pi|pi)"
PATTERNS = [
    ("pi0fast", re.compile(P0 + r"\s*_?\{?0\}?\s*[-+ ]?\s*fast", re.I)),
    ("pi0.5", re.compile(P0 + r"\s*_?\{?0\.5\}?", re.I)),
    ("pi0", re.compile(P0 + r"\s*_?\{?0\}?(?!\.5)(?!\s*[-+ ]?\s*fast)", re.I)),
    ("openvla_oft", re.compile(r"openvla[- ]?oft|openvla[- ]?rlds", re.I)),
    ("openvla", re.compile(r"openvla(?![- ]?oft)", re.I)),
    ("groot_n1", re.compile(r"gr00t[- ]?n[- ]?1|groot[- ]?n[- ]?1", re.I)),
    ("smolvla", re.compile(r"smolvla", re.I)),
    ("spatialvla", re.compile(r"spatialvla", re.I)),
    ("octo", re.compile(r"\bocto\b", re.I)),
]


def cells(row):
    return [c.strip() for c in row.split("|")]


def parse_table(t):
    """4-suite 표 → [(label, [s,o,g,l], avg)]"""
    rows = t["rows"]
    hdr_i, idx = None, {}
    for i, r in enumerate(rows[:6]):
        low = r.lower()
        if sum(s in low for s in SUITE) >= 3:
            hdr_i = i
            for j, c in enumerate(cells(r)):
                cl = c.lower()
                for s in SUITE:
                    if s in cl and s not in idx:
                        idx[s] = j
                if ("avg" in cl or "average" in cl or "mean" in cl) and "avg" not in idx:
                    idx["avg"] = j
            break
    if hdr_i is None or len([k for k in idx if k in SUITE]) < 4:
        return []
    # 랭크/중복 열이 있는 표는 열 정렬이 깨지므로 제외
    hdr_low = rows[hdr_i].lower()
    if "rank" in hdr_low or len([k for k in idx if k in SUITE]) != 4:
        return []
    if idx["long"] - idx["spatial"] != 3:
        return []
    ncol = len(cells(rows[hdr_i]))
    out = []
    for r in rows[hdr_i + 1:]:
        cs = cells(r)
        if len(cs) != ncol:
            continue
        label = " ".join(x for x in cs[:3] if x)[:90]
        vals = []
        for s in SUITE:
            j = idx[s]
            if j >= len(cs):
                vals = []
                break
            cell = re.sub(r"±\s*\\?pm?\s*[\d.]+", "", cs[j])
            m = NUM.search(cell)
            if not m or ("%" not in cell and "." not in m.group()):
                vals = []
                break
            vals.append(float(m.group()))
        if len(vals) == 4 and all(v is not None for v in vals):
            avg = None
            if "avg" in idx and idx["avg"] < len(cs):
                m = NUM.search(re.sub(r"±\s*\\?pm?\s*[\d.]+", "", cs[idx["avg"]]))
                avg = float(m.group()) if m else None
            out.append((label, vals, avg))
    return out


def main():
    arith = {"tables_checked": 0, "rows_checked": 0, "mismatch": 0, "mismatch_examples": []}
    prov = defaultdict(lambda: {"citations": 0, "match_canon": 0, "variants": Counter(), "papers": []})
    papers_with_suite_table = 0
    for f in sorted((SRC / "evidence").glob("*.json")):
        rec = json.loads(f.read_text())
        aid = rec["id"]
        own_suite_rows = 0
        for t in rec["tables"]:
            parsed = parse_table(t)
            if not parsed:
                continue
            own_suite_rows += len(parsed)
            arith["tables_checked"] += 1
            for label, vals, avg in parsed:
                if avg is None:
                    continue
                arith["rows_checked"] += 1
                if max(vals) <= 1.5:  # 0-1 스케일
                    vals = [v * 100 for v in vals]
                mean4 = statistics.mean(vals)
                tol = 0.55 if mean4 > 1.5 else 0.01
                if abs(mean4 - avg) > tol:
                    arith["mismatch"] += 1
                    if len(arith["mismatch_examples"]) < 40:
                        arith["mismatch_examples"].append(
                            {"id": aid, "label": label[:50], "suites": vals, "avg_reported": avg, "avg_computed": round(mean4, 2)})
                # provenance
                norm = re.sub(r"\s*-\s*", "-", label)
                key = None
                for k, pat in PATTERNS:
                    if pat.search(norm):
                        key = k
                        break
                if not key:
                    continue
                if max(vals) <= 1.5:
                    vals = [v * 100 for v in vals]
                v = tuple(round(x, 1) for x in vals)
                c = prov[key]
                c["citations"] += 1
                c["variants"]["/".join(f"{x:g}" for x in v)] += 1
                c["papers"].append({"id": aid, "values": v})
                canon = CANON[key]["vals"]
                if all(abs(a - b) <= 0.25 for a, b in zip(v, canon)):
                    c["match_canon"] += 1
        if own_suite_rows:
            papers_with_suite_table += 1

    out = {
        "papers_scanned": len(list((SRC / "evidence").glob("*.json"))),
        "papers_with_libero_suite_table": papers_with_suite_table,
        "arithmetic": arith,
        "provenance": {k: {"citations": v["citations"], "match_canonical": v["match_canon"],
                           "canonical_values": CANON[k]["vals"], "primary_source": CANON[k]["primary"],
                           "value_in_primary_paper": CANON[k]["in_paper"],
                           "distinct_value_sets": len(v["variants"]),
                           "top_variants": v["variants"].most_common(8),
                           "papers": v["papers"]} for k, v in prov.items()},
    }
    (SRC / "citation_audit.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("papers with 4-suite table:", papers_with_suite_table)
    print("tables:", arith["tables_checked"], "rows:", arith["rows_checked"], "mismatch:", arith["mismatch"])
    for k, v in out["provenance"].items():
        print(f'{k:12s} cites={v["citations"]:4d} canon={v["match_canonical"]:4d} distinct={v["distinct_value_sets"]:3d} {v["top_variants"][:3]}')


if __name__ == "__main__":
    main()
