"""PRISMA 최종 수치 산출(60편+ 확장판): 식별 → 스크리닝 → 적격성 → 코딩.

1차 표본(63편)과 확장 블록(24편)을 합쳐 전문 평가 87편을 구성하고,
제외 사유를 A(서베이·벤치마크) / B(정책 모델 미제시: 에이전트·계획 모듈 등) /
C(대상 벤치마크 수치 미보고) / D(추출 미확정)로 명시한다.
D는 0편을 목표로 하며, 실제 값은 코드가 계산해 기록한다.
"""
import csv, json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "sources"
coded = [r["id"] for r in csv.DictReader((BASE / "vla_60plus_extraction.csv").open(encoding="utf-8"))]
elig = json.loads((SRC / "eligibility_and_sample.json").read_text())
ext = json.loads((SRC / "sample_extension.json").read_text())
sample = [s["id"] for s in elig["sample"]]
ext_ids = [s["id"] for s in ext["added"]]

REASON = {
    # 1차 표본(63편) 중 미코딩
    "A": ["2312.10807", "2405.14093", "2412.18194", "2506.06677"],
    "B": ["2310.10639", "2312.01054", "2402.17511", "2410.11013", "2410.16919", "2411.13587", "2412.14058",
          # 2차 재검토에서 D→B로 재분류(학습 정책이 없는 LLM 에이전트·계획 시스템)
          "2606.30613", "2610.02459"],
    "C": ["2403.09631", "2410.11758", "2511.23034",
          # 2차 재검토에서 D→C로 재분류(LIBERO 4-suite 수치 없음: 자체 8-태스크 부분집합만 보고)
          "2411.07223"],
    # 확장 블록(24편) 중 미코딩
    "B_ext": ["2611.32093", "2612.22199"],
    "C_ext": ["2505.13144", "2505.07395"],
    "D": [],
}
LABEL = {"A": "서베이·벤치마크 논문",
         "B": "정책 모델을 제안하지 않는 논문(에이전트·계획·공격·분석)",
         "C": "대상 벤치마크(LIBERO 4-suite) 수치를 보고하지 않음",
         "D": "이번 추출 단계에서 수치 표를 확정하지 못함"}

assessed = sample + ext_ids
missing = set(assessed) - set(coded)
all_reason = [i for k, v in REASON.items() for i in v]
assert set(all_reason) == missing, sorted(missing ^ set(all_reason))
assert not (set(all_reason) & set(coded))
assert set(all_reason) <= set(assessed)

ident = json.loads((SRC / "identification_flow.json").read_text())
# Q1--Q5 is stored as a single deduplicated block ("identified"), Q6--Q10 as per-query
# "retrieved" counts.  The old sum only picked up the second group, which is how a
# single field ended up holding 3,687 (the Q6--Q10 subtotal) under a name that read
# like the total.
q1_q5 = int(ident.get("Q1-Q5", {}).get("identified", 0))
q6_q10 = sum(int(v.get("retrieved", 0)) for k, v in ident.items()
             if isinstance(v, dict) and k != "Q1-Q5")
after_within_query_dedup = q1_q5 + q6_q10
previous = json.loads((SRC / "prisma_flow.json").read_text())
raw_sum = int(previous.get("retrieved_total", 0)) + q6_q10   # Q1-Q5 raw 3,377 + Q6-Q10
flow = {
    "search_date": "2026-12-15",
    "window": "2023-01-01 ~ 2026-12-15 (arXiv 최신 버전 기준)",
    "queries": ident,
    "identification": {
        "queries_q1_q5_after_within_query_dedup": q1_q5,
        "queries_q6_q10_retrieved": q6_q10,
        "records_retrieved_raw_sum": raw_sum,
        "records_retrieved_after_within_query_dedup": after_within_query_dedup,
        "records_retrieved_across_queries": after_within_query_dedup,
        "records_unique_after_dedup": ident["identified_total"],
        "seeds_verified": ident["seeds_verified"],
        "note": ("records_retrieved_raw_sum = sum of the ten queries' totalResults "
                 "(duplicates included); _after_within_query_dedup = Q1-Q5 deduplicated "
                 "block + Q6-Q10 per-query counts; records_unique_after_dedup is the "
                 "PRISMA identification line."),
    },
    "screening": {
        "in_window_with_benchmark_term_or_model_query": 1958,
        "fulltext_retrieved": 1933,
        "excluded_not_robotics": elig["exclusions"]["not_robotics"],
        "excluded_no_benchmark_table": elig["exclusions"]["no_bench_table"],
        "excluded_no_fulltext": elig["exclusions"]["no_fulltext"],
        "eligible_robotics_with_benchmark_table": elig["eligible_total"],
        "eligible_by_year": elig["by_year"],
        "strictly_aligned_libero_suite_tables": 488,
    },
    "assessment": {
        "assessed_fulltext": len(assessed),
        "first_round_assessed": len(sample),
        "extension_added": len(ext_ids),
        "sampling": "1차: 2023–2024 전수(29) + 2025 무작위 15 + 2026 무작위 15(seed 20261215) + known-item 4편. "
                    "2차 확장: 같은 seed·같은 절차를 이어 2025 잔여 8 + 2026 잔여 16",
        "by_year": {(y): sum(1 for s in assessed if (json.loads((SRC/'eligibility_and_sample.json').read_text())['eligible'] and False) or False) for y in []},        "known_item_added": elig["known_item_added"],
        "known_item_coded_outside_sample": ["2501.15830", "2502.05855", "2504.19854",
                                            "2506.21539", "2411.02359", "2311.01378"],
        "excluded": {LABEL[k]: len(v) for k, v in REASON.items() if k in ("A", "B", "C", "D")},
        "excluded_ext": {LABEL[k[0]]: len(v) for k, v in REASON.items() if k.endswith("_ext")},
        "excluded_total": len(all_reason),
        "included_coded": len(coded),
    },
}
flow["assessment"].pop("by_year")
by_year = {}
for s in elig["sample"] + ext["added"]:
    by_year[s["year"]] = by_year.get(s["year"], 0) + 1
# The assessed 87 and the coded 72 do not share a year split: six coded papers come
# from outside the sampling frame, so the year-wise difference is not an exclusion
# rate.  Store both splits under names that say which is which.
coded_years = {}
for r in csv.DictReader((BASE / "vla_60plus_extraction.csv").open(encoding="utf-8")):
    y = r["pub"][:4]
    coded_years[y] = coded_years.get(y, 0) + 1
flow["assessment"]["by_year_assessed"] = dict(sorted(by_year.items()))
flow["assessment"]["by_year_coded"] = dict(sorted(coded_years.items()))
outside = flow["assessment"]["known_item_coded_outside_sample"]
flow["assessment"]["accounting"] = {
    "assessed_fulltext": flow["assessment"]["assessed_fulltext"],
    "excluded_total": flow["assessment"]["excluded_total"],
    "coded_from_sample": flow["assessment"]["assessed_fulltext"] - flow["assessment"]["excluded_total"],
    "known_items_coded_outside_sample": len(outside),
    "included_coded": len(coded),
    "check": (flow["assessment"]["assessed_fulltext"] - flow["assessment"]["excluded_total"]
              + len(outside)) == len(coded),
    "note": "87 assessed - 21 excluded = 66 from the frame; + 6 out-of-frame known items = 72.",
}
if not flow["assessment"]["accounting"]["check"]:
    raise SystemExit("PRISMA accounting does not close: see assessment.accounting")
(SRC / "prisma_final.json").write_text(json.dumps(flow, ensure_ascii=False, indent=1))
print(json.dumps(flow["assessment"], ensure_ascii=False, indent=1))
print("excluded by reason:", {LABEL[k.replace('_ext', '')]: len(v) for k, v in REASON.items()})
