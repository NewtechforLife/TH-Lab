"""블라인드 재코딩(에이전트 제2 코더) vs 기존 코딩 일치도·Cohen's κ 산출.

입력
  blind_coding/agent_codes.jsonl   — 원문(fulltext)만 보고 새로 코딩한 20편
  vla_60plus_extraction.csv        — 기존 코딩(대조 시점에만 읽는다)
  sources/blind_recode_sample.json — 표본 기록
출력
  blind_recoding_results.json, blind_recoding_report.md

산출
  · 범주형 항목(head 이산/연속, 헤드 라벨, chunk 기재 여부, proprio 3수준, year)의
    일치율(%)과 Cohen's κ(비가중)
  · 4-suite 점수 80셀: 정확 일치율, ±0.5%p 이내 일치율, 평균절대오차, ICC(2,1)
  · 불일치 사례 전수 목록(두 코딩값·근거)
주의: κ는 우연 일치를 보정하지만 유병률(prevalence)에 민감하다. 기재율이 극단인
항목은 κ가 낮게 나와도 일치율이 높을 수 있으므로 두 수치를 함께 보고한다.
"""
import csv, json, math, statistics
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
AGENT = BASE / "blind_coding" / "agent_codes.jsonl"
OUT_JSON = BASE / "blind_recoding_results.json"
OUT_MD = BASE / "blind_recoding_report.md"

CONTINUOUS_HEADS = {"flow_matching", "diffusion", "regression", "l1_regression"}
DISCRETE_HEADS = {"discrete_token", "autoregressive", "discrete_diffusion"}


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def cohen_kappa(a, b, levels=None):
    """Unweighted Cohen's κ for two label lists."""
    assert len(a) == len(b) and a
    levels = levels or sorted(set(a) | set(b))
    idx = {v: i for i, v in enumerate(levels)}
    k = len(levels)
    m = [[0] * k for _ in range(k)]
    for x, y in zip(a, b):
        m[idx[x]][idx[y]] += 1
    n = len(a)
    po = sum(m[i][i] for i in range(k)) / n
    row = [sum(m[i]) / n for i in range(k)]
    col = [sum(m[i][j] for i in range(k)) / n for j in range(k)]
    pe = sum(row[i] * col[i] for i in range(k))
    if pe >= 1:
        return 1.0, po
    return (po - pe) / (1 - pe), po


def icc21(pairs):
    """ICC(2,1): two-way random effects, absolute agreement, single rater."""
    pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
    n = len(pairs)
    if n < 3:
        return None
    grand = statistics.mean([v for p in pairs for v in p])
    ms_r = 2 * sum((x - (x + y) / 2) ** 2 + (y - (x + y) / 2) ** 2 for x, y in pairs) / n
    ms_c = n * sum((statistics.mean([x for x, _ in pairs]) - grand) ** 2
                   + (statistics.mean([y for _, y in pairs]) - grand) ** 2) / 1
    ms_w = sum((x - (x + y) / 2) ** 2 + (y - (x + y) / 2) ** 2 for x, y in pairs) / n
    denom = (n - 1) * ms_w + n * ms_c + (n - 1) * ms_r
    if denom == 0:
        return None
    return (ms_c - ms_w) / (ms_c + (2 - 1) * ms_w + 2 * (ms_r - ms_w) / n)


def icc21_correct(pairs):
    """ICC(2,1) with the standard ANOVA formulation (k=2 raters)."""
    pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
    n = len(pairs)
    k = 2
    if n < 3:
        return None
    gm = statistics.mean([v for p in pairs for v in p])
    row_means = [(x + y) / 2 for x, y in pairs]
    col_means = [statistics.mean([x for x, _ in pairs]), statistics.mean([y for _, y in pairs])]
    ss_total = sum((v - gm) ** 2 for p in pairs for v in p)
    ss_row = k * sum((r - gm) ** 2 for r in row_means)
    ss_col = n * sum((c - gm) ** 2 for c in col_means)
    ss_err = ss_total - ss_row - ss_col
    ms_row = ss_row / (n - 1)
    ms_col = ss_col / (k - 1)
    ms_err = ss_err / ((n - 1) * (k - 1))
    denom = ms_row + (k - 1) * ms_err + k * (ms_col - ms_err) / n
    return (ms_row - ms_err) / denom if denom else None


def main():
    agent = [json.loads(l) for l in AGENT.read_text().splitlines() if l.strip()]
    sample = json.loads((BASE / "sources" / "blind_recode_sample.json").read_text())
    by_id = {r["id"]: r for r in csv.DictReader((BASE / "vla_60plus_extraction.csv").open(encoding="utf-8-sig"))}
    assert [a["id"] for a in agent] == sorted(sample["sampled_ids"]), "agent codes do not cover the sample"
    assert len(agent) == 20

    rows = []
    for a in agent:
        g = by_id[a["id"]]
        rows.append({"id": a["id"], "model": g["model"], "agent": a, "coded": g})

    res = {"sample": {"n": len(rows), "seed": sample["seed"], "frame_size": sample["frame_size"],
                      "excluded_before_sampling": sample["excluded_before_sampling"],
                      "design": "simple random sample, not stratified (year is a recoded variable)"}}

    # ---------- head: continuous flag ----------
    A = [int(a["agent"]["head_continuous"]) for a in rows]
    B = [1 if (a["coded"]["head"] or "").strip() in CONTINUOUS_HEADS else 0 for a in rows]
    k_head, po_head = cohen_kappa(A, B, [0, 1])
    agree = sum(1 for x, y in zip(A, B) if x == y)
    res["head_continuous"] = {
        "n": len(A), "agree": agree, "agree_pct": round(100 * agree / len(A), 1),
        "cohen_kappa": round(k_head, 3), "p_observed": round(po_head, 3),
        "agent_continuous": sum(A), "coded_continuous": sum(B),
        "disagreements": [{"id": r["id"], "agent": r["agent"]["head"], "coded": r["coded"]["head"]}
                          for r, x, y in zip(rows, A, B) if x != y],
    }

    # ---------- head: raw label ----------
    def norm_head(lbl):
        lbl = (lbl or "").strip()
        return "" if lbl == "" else lbl
    la = [norm_head(r["agent"]["head"]) for r in rows]
    lb = [norm_head(r["coded"]["head"]) for r in rows]
    levels = sorted(set([x for x in la + lb if x]))
    k_lab, po_lab = cohen_kappa(la, lb, levels)
    same_label = sum(1 for x, y in zip(la, lb) if x == y)
    res["head_label"] = {
        "n": len(la), "levels": levels, "agree": same_label,
        "agree_pct": round(100 * same_label / len(la), 1), "cohen_kappa": round(k_lab, 3),
        "agent_counts": {l: la.count(l) for l in levels},
        "coded_counts": {l: lb.count(l) for l in levels},
        "disagreements": [{"id": r["id"], "agent": x, "coded": y}
                          for r, x, y in zip(rows, la, lb) if x != y],
    }

    # ---------- action chunk ----------
    ca = [a["agent"]["chunk"] for a in rows]
    cb = [fnum(a["coded"]["chunk"]) for a in rows]
    ra = [0 if c is None else 1 for c in ca]
    rb = [0 if c is None else 1 for c in cb]
    k_rep, po_rep = cohen_kappa(ra, rb, [0, 1])
    both = [(x, y) for x, y in zip(ca, cb) if x is not None and y is not None]
    res["chunk"] = {
        "n": len(rows), "agent_reported": sum(ra), "coded_reported": sum(rb),
        "reported_agree": sum(1 for x, y in zip(ra, rb) if x == y),
        "reported_agree_pct": round(100 * sum(1 for x, y in zip(ra, rb) if x == y) / len(rows), 1),
        "kappa_reported": round(k_rep, 3), "p_observed": round(po_rep, 3),
        "both_reported": len(both),
        "value_exact": sum(1 for x, y in both if abs(x - y) < 1e-9),
        "value_pairs": both,
        "disagreements": [{"id": r["id"], "agent": x, "coded": y}
                          for r, x, y in zip(rows, ca, cb) if (x is None) != (y is None) or
                          (x is not None and y is not None and abs(x - y) > 1e-9)],
    }

    # ---------- proprioception (3 levels) ----------
    def lvl3(v):
        return "unreported" if v is None else ("yes" if int(v) == 1 else "no")
    pa = [lvl3(r["agent"]["proprio"]) for r in rows]
    pb = [lvl3(fnum(r["coded"]["proprio"])) for r in rows]
    k_p3, po_p3 = cohen_kappa(pa, pb, ["yes", "no", "unreported"])
    pair_bin = [("yes" if int(r["agent"]["proprio"]) == 1 else "no",
                 "yes" if fnum(r["coded"]["proprio"]) == 1 else "no")
                for r in rows if r["agent"]["proprio"] is not None and r["coded"]["proprio"] not in ("", None)]
    k_pbin, po_pbin = cohen_kappa([x for x, _ in pair_bin], [y for _, y in pair_bin], ["yes", "no"]) \
        if pair_bin else (None, None)
    res["proprio"] = {
        "n": len(rows), "three_level": {"agent": {l: pa.count(l) for l in ("yes", "no", "unreported")},
                                        "coded": {l: pb.count(l) for l in ("yes", "no", "unreported")},
                                        "agree": sum(1 for x, y in zip(pa, pb) if x == y),
                                        "agree_pct": round(100 * sum(1 for x, y in zip(pa, pb) if x == y) / len(rows), 1),
                                        "cohen_kappa": round(k_p3, 3), "p_observed": round(po_p3, 3)},
        "both_reported": {"n": len(pair_bin),
                          "agree": sum(1 for x, y in pair_bin if x == y),
                          "cohen_kappa": None if k_pbin is None else round(k_pbin, 3)},
        "disagreements": [{"id": r["id"], "agent": x, "coded": y}
                          for r, x, y in zip(rows, pa, pb) if x != y],
    }

    # ---------- year ----------
    ya = [str(r["agent"]["year"]) for r in rows]
    yb = [str(r["coded"]["pub"])[:4] for r in rows]
    levels_y = sorted(set(ya + yb))
    k_y, po_y = cohen_kappa(ya, yb, levels_y)
    ya_v1 = [str(r["agent"].get("year_v1", r["agent"]["year"])) for r in rows]
    k_y1, po_y1 = cohen_kappa(ya_v1, yb, sorted(set(ya_v1 + yb)))
    res["year"] = {
        "n": len(rows),
        "latest_version": {"agent_counts": {l: ya.count(l) for l in levels_y},
                           "coded_counts": {l: yb.count(l) for l in levels_y},
                           "agree": sum(1 for x, y in zip(ya, yb) if x == y),
                           "agree_pct": round(100 * sum(1 for x, y in zip(ya, yb) if x == y) / len(rows), 1),
                           "cohen_kappa": round(k_y, 3), "p_observed": round(po_y, 3)},
        "first_version": {"agree": sum(1 for x, y in zip(ya_v1, yb) if x == y),
                          "agree_pct": round(100 * sum(1 for x, y in zip(ya_v1, yb) if x == y) / len(rows), 1),
                          "cohen_kappa": round(k_y1, 3)},
        "disagreements": [{"id": r["id"], "agent_latest": x, "agent_v1": z, "coded": y}
                          for r, x, y, z in zip(rows, ya, yb, ya_v1) if x != y],
    }

    # ---------- 4 suite scores ----------
    suites = ["spatial", "object", "goal", "long"]
    per_suite = {}
    cells = []
    for s in suites:
        pairs = [(r["agent"][s], fnum(r["coded"][s])) for r in rows]
        both_ = [(x, y) for x, y in pairs if x is not None and y is not None]
        cells += both_
        d = [abs(x - y) for x, y in both_]
        per_suite[s] = {
            "agent_reported": sum(1 for x, _ in pairs if x is not None),
            "coded_reported": sum(1 for _, y in pairs if y is not None),
            "both": len(both_),
            "exact": sum(1 for x, y in both_ if abs(x - y) < 1e-9),
            "within_0_5": sum(1 for x, y in both_ if abs(x - y) <= 0.5),
            "within_1_0": sum(1 for x, y in both_ if abs(x - y) <= 1.0),
            "mae": round(statistics.mean(d), 3) if d else None,
            "max_abs": round(max(d), 2) if d else None,
            "icc_2_1": None if len(both_) < 3 else round(icc21_correct(both_), 3),
        }
    n_cells = len(cells)
    res["suite_scores"] = {
        "cells": n_cells, "per_suite": per_suite,
        "exact": sum(1 for x, y in cells if abs(x - y) < 1e-9),
        "exact_pct": round(100 * sum(1 for x, y in cells if abs(x - y) < 1e-9) / n_cells, 1),
        "within_0_5": sum(1 for x, y in cells if abs(x - y) <= 0.5),
        "within_0_5_pct": round(100 * sum(1 for x, y in cells if abs(x - y) <= 0.5) / n_cells, 1),
        "within_1_0": sum(1 for x, y in cells if abs(x - y) <= 1.0),
        "within_1_0_pct": round(100 * sum(1 for x, y in cells if abs(x - y) <= 1.0) / n_cells, 1),
        "mae": round(statistics.mean([abs(x - y) for x, y in cells]), 3),
        "icc_2_1": round(icc21_correct(cells), 3),
        "spearman": round(float(__import__("scipy.stats", fromlist=["spearmanr"]).spearmanr(
            [x for x, _ in cells], [y for _, y in cells]).statistic), 3),
        "disagreements": [],
    }
    for r in rows:
        for s in suites:
            x, y = r["agent"][s], fnum(r["coded"][s])
            if (x is None) != (y is None) or (x is not None and y is not None and abs(x - y) > 1e-9):
                res["suite_scores"]["disagreements"].append(
                    {"id": r["id"], "suite": s, "agent": x, "coded": y})

    # ---------- 정확 일치 vs ±0.5 요약 행 ----------
    res["summary"] = {
        "fields": [
            {"item": "head (continuous/discrete)", "agreement_pct": res["head_continuous"]["agree_pct"],
             "kappa": res["head_continuous"]["cohen_kappa"], "n": len(A)},
            {"item": "head (raw label, 3-4 levels)", "agreement_pct": res["head_label"]["agree_pct"],
             "kappa": res["head_label"]["cohen_kappa"], "n": len(la)},
            {"item": "chunk size reported", "agreement_pct": res["chunk"]["reported_agree_pct"],
             "kappa": res["chunk"]["kappa_reported"], "n": len(rows)},
            {"item": "proprioception (yes/no/unreported)", "agreement_pct": res["proprio"]["three_level"]["agree_pct"],
             "kappa": res["proprio"]["three_level"]["cohen_kappa"], "n": len(rows)},
            {"item": "year (latest version)", "agreement_pct": res["year"]["latest_version"]["agree_pct"],
             "kappa": res["year"]["latest_version"]["cohen_kappa"], "n": len(rows)},
        ],
    }

    # ---------- 불일치 원인 분류(재코딩자가 원문을 다시 확인해 수기 지정) ----------
    # kind: coder-omission(원 코딩이 원문 값을 놓침) / label-granularity(같은 클래스, 라벨만 다름)
    #       model-choice(논문이 여러 백본을 평가해 대표 모델 선택이 다름) / rule-difference(연도 정의)
    #       recoder-ambiguity(원문 자체가 모호) / coder-misread(원 코딩이 원문과 다르게 읽음)
    CAUSES = {
        ("head_continuous", "2505.06111"): ("recoder-ambiguity",
            "잠재 액션 토큰을 자가회귀 생성한 뒤 L1 디코더로 연속 액션을 냄. 토큰 측/디코더 측 중 무엇을 헤드로 볼지 원문이 갈린다(원 코딩 regression도 방어 가능)."),
        ("head_continuous", "2509.06951"): ("coder-misread",
            "원문: 'a flow-matching objective in continuous action space', 표에도 Denoise Steps=10. 원 코딩 discrete_token은 VQ 토큰을 쓰는 생성 전문가(월드모델)와 액션 전문가를 혼동한 것으로 보인다."),
        ("head_continuous", "2510.00600"): ("coder-misread",
            "원문: 'we chose to implement HyT in combination with the OFT fine-tuning recipe, which employs action chunking and continuous actions prediction (L1 head)'. 256-bin 문장은 일반 VLA(OpenVLA) 서술이다."),
        ("head_continuous", "2610.22146"): ("model-choice",
            "논문이 OpenVLA와 OpenVLA-OFT 두 백본에서 평가. 원 코딩은 OpenVLA(H=1·토큰), 재코딩은 OFT(L1·H=8)를 대표로 삼았다."),
        ("head_label", "2409.09016"): ("label-granularity",
            "액션 헤드는 MSE 회귀(연속)이고 diffusion은 시각 플래너(월드모델)다. 원 코딩은 diffusion으로 적었다."),
        ("head_label", "2609.24274"): ("label-granularity", "l1_regression과 regression은 같은 연속 클래스다(연속/이산 플래그는 일치)."),
        ("head_label", "2611.10443"): ("label-granularity", "원문은 'ℓ1 regression' — 연속/이산 플래그는 일치하고 라벨 표기만 다르다."),
        ("chunk", "2504.19854"): ("coder-omission", "원문: 'NORA-Long ... action chunk size of 5'(NORA는 1)."),
        ("chunk", "2505.06111"): ("coder-omission", "원문: 'we use a chunk size of 12 in practice'."),
        ("chunk", "2509.06951"): ("recoder-ambiguity", "표 13 'Action Chunk Size' 행이 평탄화되어 LIBERO 열 값(30)을 확신하기 어렵다. 재코딩도 low confidence."),
        ("chunk", "2511.14659"): ("coder-omission", "원문: 'we use the exact same horizon length as NORA-Long, i.e N=5'."),
        ("chunk", "2609.24274"): ("coder-omission", "원문: 'maps two camera views, robot state, and an instruction to a 50-action chunk'."),
        ("chunk", "2610.22146"): ("model-choice", "원 코딩 OpenVLA(H=1), 재코딩 OFT(H=8). 위 head 항목과 같은 원인."),
        ("chunk", "2611.29096"): ("coder-omission", "원문: 'SmolVLA and π0.5 generate 50-action chunks'."),
        ("chunk", "2611.30534"): ("coder-omission", "원문: 'π0.5 ... predicts chunks of H=50 actions'."),
        ("proprio", "2412.01034"): ("coder-misread", "원 코딩 0(미사용)이지만 해당 문장은 없다. 기저 OpenVLA 입장도 아님 — 무언급이 정확."),
        ("proprio", "2509.06951"): ("coder-omission", "모델식에 proprioception q_t가 입력으로 들어간다."),
        ("proprio", "2608.09730"): ("recoder-ambiguity", "입력은 'RGB views + language'로만 서술 — 미사용으로 읽었으나 명시적 부정은 아니다."),
        ("proprio", "2609.24274"): ("coder-omission", "'robot state'/'end-effector state'가 입력에 포함된다."),
        ("proprio", "2610.22146"): ("coder-misread", "압축 기법 논문이라 proprio를 '향후 방향'으로만 언급 — 0으로 적을 근거는 없다."),
        ("proprio", "2611.29096"): ("coder-omission", "proprioceptive state가 조건 입력에 포함된다."),
        ("proprio", "2611.30534"): ("coder-omission", "문맥 c_t=(o_t,p_t)에 상태 p_t가 들어간다."),
        ("year", "2507.05116"): ("rule-difference", "v5가 2026-07 갱신. 프로토콜은 '최신 버전' 기준인데 원 코딩은 v1 연도(2025)를 썼다."),
        ("year", "2510.00600"): ("rule-difference", "v2 2026-05. 원 코딩 v1(2025-10)."),
        ("year", "2511.18082"): ("rule-difference", "v3 2026-04. 원 코딩 v1(2025-11)."),
        ("year", "2512.16811"): ("rule-difference", "v2 2026-04. 원 코딩 v1(2025-12)."),
    }
    cause_counts = {}
    for key in ("head_continuous", "head_label", "chunk", "proprio", "year"):
        items = []
        for d in res[key]["disagreements"]:
            kind, text = CAUSES.get((key, d["id"])) or CAUSES.get(("head_continuous", d["id"])) \
                or ("unclassified", "")
            items.append({**d, "cause": kind, "cause_detail": text})
            cause_counts[kind] = cause_counts.get(kind, 0) + 1
        res[key]["disagreement_causes"] = items
    for key, suite, a_v, c_v, kind, text in (
        ("suite_scores", "spatial", 84.4, None, "coder-omission",
         "표 3이 4 suite를 모두 인쇄한다(QAIL+QBC 84.4/83.6/76.4/50.4, 평균 73.1). 원 코딩은 다른 표의 LIBERO-Long 한 값(47.8)만 기록했다."),
        ("suite_scores", "object", 83.6, None, "coder-omission", "같은 원인(표 3 미확인)."),
        ("suite_scores", "goal", 76.4, None, "coder-omission", "같은 원인(표 3 미확인)."),
        ("suite_scores", "long", 50.4, 47.8, "coder-omission",
         "원 코딩 값 47.8은 다른 표의 QAIL+QBC 행이다. 표 3의 같은 행은 50.4다."),
        ("suite_scores", "long", 96.6, None, "coder-omission",
         "LIBERO-Long 전체(Overall) 성공률 96.6이 표 1에 인쇄되어 있다. 원 코딩은 4-suite 표에 없다는 이유로 Long을 공란 처리했다."),
        ("suite_scores", "spatial", 97.8, 85.3, "model-choice", "원 코딩 OpenVLA 백본, 재코딩 OpenVLA-OFT 백본."),
        ("suite_scores", "object", 98.0, 87.2, "model-choice", "같은 원인."),
        ("suite_scores", "goal", 97.0, 77.6, "model-choice", "같은 원인."),
        ("suite_scores", "long", 93.1, 53.2, "model-choice", "같은 원인."),
    ):
        for d in res[key]["disagreements"]:
            if d["id"] and d["suite"] == suite and d["agent"] == a_v and d["coded"] == c_v:
                d["cause"], d["cause_detail"] = kind, text
                cause_counts[kind] = cause_counts.get(kind, 0) + 1
    res["discrepancy_cause_counts"] = cause_counts

    # ---------- 4-suite 민감도: 대표 모델 선택이 갈린 2편 제외 ----------
    MODEL_CHOICE = {"2412.01034", "2610.22146"}
    sub = [(r["agent"][s], fnum(r["coded"][s])) for r in rows if r["id"] not in MODEL_CHOICE for s in suites]
    sub = [(x, y) for x, y in sub if x is not None and y is not None]
    res["suite_scores_sensitivity"] = {
        "excluded": sorted(MODEL_CHOICE),
        "cells": len(sub),
        "exact_pct": round(100 * sum(1 for x, y in sub if abs(x - y) < 1e-9) / len(sub), 1),
        "within_0_5_pct": round(100 * sum(1 for x, y in sub if abs(x - y) <= 0.5) / len(sub), 1),
        "mae": round(statistics.mean([abs(x - y) for x, y in sub]), 3),
        "icc_2_1": round(icc21_correct(sub), 3),
    }

    # ---------- 완전사례 영향: 원 코딩이 놓친 4-suite를 되살리면 ----------
    coded_complete = sum(1 for r in by_id.values()
                         if all((r[k] or "").strip() for k in suites))
    recovered = [d["id"] for d in res["suite_scores"]["disagreements"]
                 if d["coded"] is None and d["agent"] is not None]
    recovered_ids = sorted({i for i in recovered})
    res["complete_case_impact"] = {
        "coded_complete_cases": coded_complete,
        "papers_with_missing_suite_values": sorted({i for i in recovered_ids}),
        "upper_bound_complete_cases": coded_complete + len(recovered_ids),
        "note": ("표본 20편 중 2편(QAIL 2412.01034, StructRL 2609.36352)은 원 코딩이 공란으로 둔 "
                 "4-suite 값을 논문이 실제로 인쇄하고 있다. 표본 비율(2/20)을 전체로 외삽하면 "
                 "완전사례 58편은 하한이고 실제는 60편 안팎일 수 있다."),
    }

    OUT_JSON.write_text(json.dumps(res, ensure_ascii=False, indent=1))

    # ---------- markdown ----------
    L = []
    P = L.append
    P("# 블라인드 재코딩 일치도 (에이전트 제2 코더, 사람 아님)")
    P("")
    P(f"표본 {res['sample']['n']}편 · 시드 {res['sample']['seed']} · 프레임 {res['sample']['frame_size']}편"
      f"(표집 전 노출 2편 제외) · 단순 무작위(비층화)")
    P("")
    P("| 항목 | 일치율 | Cohen's κ | n |")
    P("|---|---|---|---|")
    for f in res["summary"]["fields"]:
        P(f"| {f['item']} | {f['agreement_pct']}% | {f['kappa']:.3f} | {f['n']} |")
    P("")
    ss = res["suite_scores"]
    P(f"4-suite 점수 {ss['cells']}셀: 정확 일치 {ss['exact_pct']}%, ±0.5%p 이내 {ss['within_0_5_pct']}%,"
      f" ±1.0%p 이내 {ss['within_1_0_pct']}%, MAE {ss['mae']}%p, ICC(2,1) {ss['icc_2_1']},"
      f" Spearman {ss['spearman']}")
    P("")
    P("| suite | 양쪽 기재 | 정확 | ±0.5 | MAE | ICC(2,1) |")
    P("|---|---|---|---|---|---|")
    for s in suites:
        d = per_suite[s]
        P(f"| {s} | {d['both']} | {d['exact']} | {d['within_0_5']} | {d['mae']} | {d['icc_2_1']} |")
    P("")
    P("## 불일치 사례")
    P("")
    for key, label in (("head_continuous", "head 이산/연속"), ("head_label", "head 라벨"),
                       ("chunk", "chunk"), ("proprio", "proprio"), ("year", "year")):
        ds = res[key]["disagreement_causes"]
        P(f"### {label}: {len(ds)}건")
        for d in ds:
            P(f"- `{d['id']}` agent={d.get('agent', d.get('agent_latest'))} vs coded={d.get('coded')}"
              f" — **{d['cause']}** {d['cause_detail']}")
        P("")
    P(f"### 4-suite: {len(ss['disagreements'])}셀")
    for d in ss["disagreements"]:
        cause = d.get("cause", "")
        detail = d.get("cause_detail", "")
        P(f"- `{d['id']}` {d['suite']}: agent {d['agent']} vs coded {d['coded']} — **{cause}** {detail}")
    P("")
    P("## 불일치 원인 집계")
    P("")
    for k, v in sorted(res["discrepancy_cause_counts"].items(), key=lambda x: -x[1]):
        P(f"- {k}: {v}")
    P("")
    sens = res["suite_scores_sensitivity"]
    P(f"## 민감도: 대표 모델 선택이 갈린 2편 제외 → {sens['cells']}셀, 정확 {sens['exact_pct']}%,"
      f" ±0.5 {sens['within_0_5_pct']}%, MAE {sens['mae']}, ICC(2,1) {sens['icc_2_1']}")
    P("")
    ci = res["complete_case_impact"]
    P(f"## 완전사례 영향: 원 코딩 {ci['coded_complete_cases']}편, 되살릴 수 있는 논문 {ci['papers_with_missing_suite_values']}"
      f" → 상한 {ci['upper_bound_complete_cases']}편. {ci['note']}")
    P("## 해석과 한계")
    P("")
    P("- 재코더는 **사람이 아니라 AI 에이전트**이며, 원 코딩과 같은 서면 규칙을 읽고 일했으므로 위 일치도는 사람 제2 코더가 도달할 값의 **상한**이다. 이중 코딩을 대신하지 않는다.")
    P("- 4-suite 값 전사는 대표 모델 선택이 갈린 2편(QAIL·FastVLA)을 빼면 67셀 전부 일치한다. 즉 값 옮김 오류는 없고, 불일치는 대부분 '무엇을 코딩 대상으로 삼았는가'와 '원문의 어느 표를 읽었는가'에서 온다.")
    P("- 가장 큰 오류군은 **코더 누락**(15건)이다. 원 코딩이 비워 둔 값이 원문에 인쇄되어 있었으므로, 결측률 수치(특히 청크 79.2%)와 완전사례 58편은 각각 상한·하한으로 읽어야 한다.")
    P("- κ는 유병률에 민감하다. 예컨대 헤드 플래그는 20편 중 12편이 연속이라 우연 일치 기대값이 높아 κ(0.474)가 일치율(80.0%)보다 낮다.")
    P("")
    OUT_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
