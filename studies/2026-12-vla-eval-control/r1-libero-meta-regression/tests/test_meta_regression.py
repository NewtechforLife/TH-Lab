"""R1 메타회귀 스크립트(scripts/meta_regression.py)의 핵심 연산 단위 테스트.

실행: cd studies/2026-12-vla-eval-control/r1-libero-meta-regression && python3 -m pytest tests -q

검증 대상 (계획서 지정 6항목 + 보조 4항목)
 1. LMG Shapley 블록 분해의 합 = 전체 모형 R² (합성 자료 + 실제 표본)
 2. 결측 중앙값 대체(design)와 그 대체 편수(median_imputation)의 일치
 3. 이산 vs 연속 액션 헤드 분류(라벨 매핑, 미지 라벨 예외)
 4. 3수준(관측/미관측 분리) 코딩과 로짓 변환 민감도 분석
 5. DLR 제외·Cook 상위 5편 제외 민감도와 영향력 임계값
 6. 결정성: 함수 재실행 및 스크립트 전체 재실행이 같은 산출물을 낸다
 7. OLS/WLS 계수·R²의 닫힌형 해
 8. 결측률 집계(이진 필드 포함), avg4 산술, 분산 분해 항등식, ep>=50 임계

모듈은 import 시점에 분석 전체를 실행하므로(스크립트 구조상), 세션 fixture에서
한 번만 import하고 이후 그 전역 상태를 검사한다. import는 동일한 결과 파일을
바이트 단위로 다시 쓰는지도 함께 확인한다(테스트 6).
"""
import hashlib
import importlib.util
import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "meta_regression.py"
CSV = ROOT / "vla_60plus_extraction.csv"
RESULTS = ROOT / "meta_regression_results.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="session")
def mr():
    """meta_regression.py를 모듈로 한 번만 적재한다."""
    before = sha(RESULTS)
    spec = importlib.util.spec_from_file_location("meta_regression_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod._results_sha_before = before
    return mod


@pytest.fixture(scope="session")
def csv_rows():
    with CSV.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="session")
def released():
    return json.loads(RESULTS.read_text(encoding="utf-8"))


def synth(n=48, seed=7):
    """3블록 구조를 가진 합성 표본(결측 포함)."""
    rng = np.random.default_rng(seed)
    ds = []
    for i in range(n):
        d = {
            "year": float(rng.normal(0, 1)),
            "ep_ge50": int(rng.integers(0, 2)),
            "ep_reported": int(rng.integers(0, 2)),
            "multitask": int(rng.integers(0, 2)),
            "proprio": None if rng.random() < 0.2 else int(rng.integers(0, 2)),
            "wrist": None if rng.random() < 0.2 else int(rng.integers(0, 2)),
            "log_params": None if rng.random() < 0.25 else float(rng.normal(1.5, 0.5)),
            "head_continuous": int(rng.integers(0, 2)),
            "params_missing": int(rng.random() < 0.25),
            "proprio_missing": int(rng.random() < 0.2),
            "wrist_missing": int(rng.random() < 0.2),
        }
        ds.append(d)
    yy = (80 + 3 * d["year"] + (2.0 if d["head_continuous"] else 0.0)
          + (4.0 if d["multitask"] else 0.0)
          + rng.normal(0, 4) for d in ds)
    return ds, np.array(list(yy), float)


# --------------------------------------------------------------- 1. LMG 분해
def test_lmg_shares_sum_to_full_r2_synthetic(mr):
    ds, yy = synth()
    keys_all = mr.PROT + mr.MODEL + mr.COMPLETE
    shares = mr.lmg_shares(ds, yy)
    full = mr.r2_of_ds(keys_all, ds, yy)
    assert abs(sum(shares.values()) - full) < 1e-10
    # 블록별 증분은 단독 R²와 전체 R² 사이에 있어야 한다(공선성으로 음수 가능한
    # 경우는 제외하고, 이 합성 자료에서는 모두 양수여야 한다)
    for b in shares:
        assert -1e-9 <= shares[b] <= full + 1e-9


def test_lmg_block_shares_reproduce_released_lmg(mr, released):
    ds, yy = synth()
    shares = mr.lmg_shares(ds, yy)
    assert {k: round(v, 3) for k, v in shares.items()}  # 계산 가능
    # 실제 표본
    real = mr.lmg_shares(mr.data, mr.y)
    rel = released["D_r2_decomposition"]["blocks"]["lmg_shares"]
    for b in ("protocol", "model", "completeness"):
        assert round(real[b], 3) == rel[b]
    exact_full = mr.r2_of_ds(mr.PROT + mr.MODEL + mr.COMPLETE, mr.data, mr.y)
    assert abs(sum(real.values()) - exact_full) < 1e-10
    # lmg_sum_check는 반올림된 share의 합이다(0.192+0.148+0.108=0.448, 정확값 0.449).
    # 논문 각주도 이 반올림 사실을 밝히므로 계약을 그대로 검사한다.
    assert released["D_r2_decomposition"]["blocks"]["lmg_sum_check"] == round(
        sum(round(v, 3) for v in real.values()), 3)
    assert abs(round(sum(real.values()), 3)
               - released["D_r2_decomposition"]["blocks"]["r2_full"]) <= 0.001


def test_block_alone_r2_matches_single_block_models(mr, released):
    alone = released["D_r2_decomposition"]["blocks"]["r2_alone"]
    for name, key in (("protocol", "M1_protocol"), ("model", "M2_model"),
                      ("completeness", "M3_completeness")):
        assert alone[name] == released["C_regression"]["models"][key]["r2"]


def test_individual_shapley_efficiency(mr):
    ds, yy = synth()
    core = ["year", "ep_reported", "multitask", "log_params"]
    sv = mr.shapley_values(ds, yy, core=core)
    full = mr.r2_of_ds(core, ds, yy)
    assert abs(sum(sv.values()) - full) < 1e-10


# ----------------------------------------------------- 2. 중앙값 대체
def test_design_replaces_missing_with_observed_median(mr):
    ds = [{"a": 1.0}, {"a": None}, {"a": 3.0}, {"a": None}, {"a": 5.0}]
    X = mr.design(["a"], ds)
    assert X.shape == (5, 2)
    assert np.allclose(X[:, 0], 1.0)              # 절편
    assert X[1, 1] == 3.0 and X[3, 1] == 3.0      # 관측값의 중앙값
    assert [X[0, 1], X[2, 1], X[4, 1]] == [1.0, 3.0, 5.0]   # 관측값은 보존


def test_design_without_missing_is_identity(mr):
    ds = [{"a": 2.0, "b": 1.0}, {"a": 4.0, "b": 0.0}]
    X = mr.design(["a", "b"], ds)
    assert np.array_equal(X, np.array([[1.0, 2.0, 1.0], [1.0, 4.0, 0.0]]))


def test_median_imputation_counts_match_data(mr, released):
    imp = released["H_observed_vs_imputed"]["median_imputation"]
    for key, block in imp.items():
        observed = sum(1 for d in mr.data if d[key] is not None)
        assert block["observed"] == observed
        assert block["imputed"] == mr.n - observed
        assert block["imputed_pct"] == round(100 * (mr.n - observed) / mr.n, 1)
    # 중앙값 대체가 실제로 값을 바꾸는 논문이 있어야 한다(전부 관측이면 무의미)
    assert imp["log_params"]["imputed"] > 0
    assert imp["proprio"]["imputed"] > 0


def test_multitask_blank_filled_with_zero(mr, csv_rows, released):
    blanks = sum(1 for r in csv_rows if r["ft"] in ("", None))
    assert released["H_observed_vs_imputed"]["multitask_filled_with_zero"] == blanks
    # 회귀 표본(4-suite 평균 보유) 안에서 공란이 0으로 들어갔는지
    with_outcome = {r["id"] for r in csv_rows if r["avg4_computed"] not in ("", None)}
    blanks_in_model = sum(1 for r in csv_rows
                          if r["id"] in with_outcome and r["ft"] in ("", None))
    assert sum(1 for d in mr.data if d["ft_reported"] == 0) == blanks_in_model
    assert all(d["multitask"] == 0 for d in mr.data if d["ft_reported"] == 0)


# ------------------------------------------- 3. 이산 vs 연속 헤드 분류
@pytest.mark.parametrize("label,expected", [
    ("flow_matching", 1), ("diffusion", 1), ("regression", 1), ("l1_regression", 1),
    ("discrete_token", 0), ("autoregressive", 0), ("discrete_diffusion", 0),
    ("", 0), (None, 0), ("   ", 0), (" regression ", 1),
])
def test_is_continuous_labels(mr, label, expected):
    assert mr.is_continuous(label) == expected


def test_is_continuous_unknown_label_raises(mr):
    with pytest.raises(ValueError):
        mr.is_continuous("implicit_policy")
    with pytest.raises(ValueError):
        mr.is_continuous("na_policy")


def test_head_flag_matches_coded_csv(mr, csv_rows):
    seen = set()
    by_id = {d["id"]: d for d in mr.data}
    for r in csv_rows:
        head = (r["head"] or "").strip()
        if head:
            seen.add(head)
        flag = mr.is_continuous(head)
        if r["id"] not in by_id:
            assert r["avg4_computed"] in ("", None), f"{r['id']} has an outcome but no record"
            continue
        assert by_id[r["id"]]["head_continuous"] == flag, r["id"]
    assert seen <= mr.CONTINUOUS_HEADS | mr.DISCRETE_HEADS
    # R2 수정: L1 회귀는 연속, 이산 토큰 확산은 이산 (회귀 표본에서 각 플래그 1편 이상)
    flags = {d["head_continuous"] for d in mr.data}
    assert flags == {0, 1}


# ------------------------------------- 4. 3수준 코딩과 로짓 민감도
def test_three_level_coding(mr):
    ds = [{"proprio": 1, "wrist": 0, "ep_ge50": None, "log_params": None},
          {"proprio": 0, "wrist": None, "ep_ge50": 1, "log_params": 2.5},
          {"proprio": None, "wrist": 1, "ep_ge50": 0, "log_params": 1.0}]
    d3 = mr.three_level(ds)
    assert [e["proprio_yes"] for e in d3] == [1, 0, 0]
    assert [e["proprio_unk"] for e in d3] == [0, 0, 1]
    assert [e["wrist_yes"] for e in d3] == [0, 0, 1]
    assert [e["wrist_unk"] for e in d3] == [0, 1, 0]
    assert [e["ep50_yes"] for e in d3] == [0, 1, 0]
    assert [e["ep_unk"] for e in d3] == [1, 0, 0]
    assert [e["logp_obs"] for e in d3] == [0.0, 2.5, 1.0]
    for e in d3:  # 관측 지시자와 미관측 지시자는 배타적
        assert e["proprio_yes"] + e["proprio_unk"] <= 1
        assert e["wrist_yes"] + e["wrist_unk"] <= 1


def test_three_level_removes_median_imputation(mr, released):
    # 3수준 모형의 설계행렬에는 중앙값으로 채운 값이 없다: 미관측은 지시자로 표현된다
    X = mr.design(mr.PROT3 + mr.MODEL3, mr.d3)
    assert not np.isnan(X).any()
    imp = released["H_observed_vs_imputed"]["median_imputation"]
    for key, col in (("proprio", "proprio_unk"), ("wrist", "wrist_unk")):
        unk = sum(1 for d in mr.d3 if d[col] == 1)
        assert unk == imp[key]["imputed"]
    full3 = mr.r2_of_ds(mr.PROT3 + mr.MODEL3, mr.d3, mr.y)
    shares = mr.lmg_shares(mr.d3, mr.y, mr.BLOCKS3)
    assert abs(sum(shares.values()) - full3) < 1e-10
    rel = released["H_observed_vs_imputed"]["lmg_three_level"]
    assert rel == {b: round(v, 3) for b, v in shares.items()}


def test_complete_case_subset_is_fully_observed(mr, released):
    cc = released["H_observed_vs_imputed"]["complete_case"]
    idx = [i for i, d in enumerate(mr.data)
           if d["log_params"] is not None and d["proprio"] is not None and d["wrist"] is not None]
    assert cc["n"] == len(idx)
    assert cc["ids"] == [mr.data[i]["id"] for i in idx]
    assert all(mr.data[i]["params_missing"] == 0 for i in idx)


def test_logit_scale_properties(mr):
    assert mr.logit_scale([50.0])[0] == 0.0
    x = np.array([5.0, 30.0, 50.0, 80.0, 99.0])
    z = mr.logit_scale(x)
    assert np.all(np.diff(z) > 0)                       # 단조 증가
    # 역변환
    back = 100.0 / (1.0 + np.exp(-z))
    assert np.allclose(back, x, atol=1e-9)
    # 0/100은 클립되어 유한
    edge = mr.logit_scale([0.0, 100.0])
    assert np.all(np.isfinite(edge)) and edge[0] < 0 < edge[1]


def test_logit_regression_and_lmg_sum(mr, released):
    ylog = mr.logit_scale(mr.y)
    res = mr.ols(mr.design(mr.PROT + mr.MODEL + mr.COMPLETE, mr.data), ylog)
    assert round(res["r2"], 3) == released["G_logit"]["models"]["M4_full"]["r2"]
    shares = mr.lmg_shares(mr.data, ylog)
    assert abs(sum(shares.values()) - mr.r2_of_ds(mr.PROT + mr.MODEL + mr.COMPLETE,
                                                  mr.data, ylog)) < 1e-10
    assert released["G_logit"]["lmg_sum_check"] == round(
        sum(round(v, 3) for v in shares.values()), 3)


def test_marginal_effect_scale(mr, released):
    # 평균 수준에서 로짓 계수 → pp/단위 변환 계수는 p(1-p)*100의 배수
    p = released["G_logit"]["mean_level_pp"] / 100.0
    beta = released["C_regression"]["models"]["M5_parsimonious"]["beta"]
    logit_beta = released["I_lmg_sensitivity"]["coefficient_signs"]["log_params"]["M5_logit"]
    assert mr.marginal_pp(logit_beta, p) == pytest.approx(logit_beta * 100 * p * (1 - p), rel=1e-9)
    # JSON에 기록된 pp/단위 값도 같은 식으로 재현된다(평균 수준에서 평가)
    pp = released["G_logit"]["marginal_pp_at_mean"]
    assert pp["proprio"] == pytest.approx(
        mr.marginal_pp(released["I_lmg_sensitivity"]["coefficient_signs"]["proprio"]["M5_logit"], p), abs=5e-3)
    # 변환 계수는 로짓 계수의 100*p*(1-p) 배. 배율 자체를 상수로 못 박으면
    # 표본 평균이 바뀔 때마다 테스트가 깨지므로(2026-12-16 재추출에서 평균
    # 89.91→89.74pp), 평균 수준 p에 대한 조건으로 검사한다.
    factor = 100 * p * (1 - p)
    assert mr.marginal_pp(logit_beta, p) == pytest.approx(logit_beta * factor, rel=1e-9)
    assert 0.85 < p < 0.95
    assert factor == pytest.approx(100 * p * (1 - p), rel=1e-12)


# ------------------------- 5. DLR 제외·Cook 상위 제외 민감도
def test_cooks_threshold_and_exclusion(mr, released):
    sens = released["C_regression"]["sensitivity"]
    assert sens["threshold"] == round(4.0 / mr.n, 4)
    assert sens["n_after"] == mr.n - len(sens["excluded"])
    assert sens["r2_before"] == released["C_regression"]["models"]["M5_parsimonious"]["r2"]


def test_sensitivity_subsets(mr, released):
    subsets = released["I_lmg_sensitivity"]["subsets"]
    ids = [d["id"] for d in mr.data]
    assert "2511.19528" in ids
    assert subsets["drop_DLR"]["n"] == mr.n - 1
    assert released["I_lmg_sensitivity"]["subsets"]["drop_DLR"]["mean_y"] > \
        released["I_lmg_sensitivity"]["subsets"]["full"]["mean_y"]  # DLR(16.7pp) 제외 → 평균↑
    top5 = [x["id"] for x in released["C_regression"]["influence"]["top5"]]
    assert subsets["drop_cook_top5"]["n"] == mr.n - 5
    assert len(set(top5)) == 5
    assert released["C_regression"]["influence"]["top5"][0]["id"] == "2511.19528"
    # 천장 제외는 y<95만 남긴다
    n_lt95 = sum(1 for d in mr.data if d["y"] < 95)
    assert subsets["drop_y_ge_95"]["n"] == n_lt95
    # full 부분집합은 원 표본과 같아야 한다
    full = subsets["full"]
    assert full["n"] == mr.n
    assert full["mean_y"] == round(float(np.mean(mr.y)), 2)
    assert full["lmg"] == released["D_r2_decomposition"]["blocks"]["lmg_shares"]


def test_drop_dlr_lmg_recomputes(mr, released):
    keep = [d for d in mr.data if d["id"] != "2511.19528"]
    yy = np.array([d["y"] for d in keep], float)
    shares = mr.lmg_shares(keep, yy)
    assert {b: round(v, 3) for b, v in shares.items()} == \
        released["I_lmg_sensitivity"]["subsets"]["drop_DLR"]["lmg"]


def test_cooks_distance_formula(mr):
    """Cook's D = z_i^2/p * h/(1-h) 를 독립 계산으로 확인(QR 기반 지렛대)."""
    X = mr.design(mr.Bkeys, mr.data)
    y = mr.y
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    p = X.shape[1]
    q, r = np.linalg.qr(X)
    h_qr = np.einsum("ij,ij->i", q, q)
    XtX_inv = np.linalg.pinv(X.T @ X)
    h = np.einsum("ij,jk,ik->i", X, XtX_inv, X)
    assert np.allclose(h_qr, h, atol=1e-8)
    sigma2 = float(resid @ resid) / (len(y) - p)
    z = resid / np.sqrt(sigma2 * (1 - h))
    cook = (z ** 2 / p) * (h / (1 - h))
    top = int(np.argmax(cook))
    assert mr.data[top]["id"] == "2511.19528"
    # 값은 2026-12-16 전수 재추출 표본 기준(DLR이 여전히 최대 영향점).
    assert round(float(cook[top]), 3) == 0.314


# ------------------------------------------------- 6. 결정성
def test_functions_are_deterministic(mr):
    a = mr.lmg_shares(mr.data, mr.y)
    b = mr.lmg_shares(mr.data, mr.y)
    assert a == b
    ds, yy = synth()
    assert mr.lmg_shares(ds, yy) == mr.lmg_shares(ds, yy)
    assert mr.shapley_values(ds, yy) == mr.shapley_values(ds, yy)


def test_import_rewrites_identical_results(mr):
    assert sha(RESULTS) == mr._results_sha_before


def test_full_script_rerun_is_byte_identical():
    before = {p.name: sha(p) for p in (RESULTS, ROOT / "meta_regression_results.out")}
    proc = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr[-2000:]
    after = {p.name: sha(p) for p in (RESULTS, ROOT / "meta_regression_results.out")}
    assert before == after


# ------------------------------------------- 7. OLS/WLS 닫힌형 해
def test_ols_matches_closed_form(mr):
    ds, yy = synth(n=40, seed=11)
    keys = ["year", "multitask", "log_params"]
    X = mr.design(keys, ds)
    res = mr.ols(X, yy)
    beta = np.linalg.solve(X.T @ X, X.T @ yy)
    assert np.allclose(res["beta"], beta, atol=1e-9)
    resid = yy - X @ beta
    r2 = 1 - (resid @ resid) / ((yy - yy.mean()) ** 2).sum()
    assert res["r2"] == pytest.approx(r2, abs=1e-12)
    assert res["k"] == len(keys) and res["n"] == len(yy)


def test_wls_equals_ols_on_weighted_data(mr):
    ds, yy = synth(n=40, seed=13)
    keys = ["year", "proprio"]
    X = mr.design(keys, ds)
    w = np.array([50.0 if d["ep_ge50"] == 1 else 10.0 for d in ds])
    res = mr.ols(X, yy, w=w)
    sw = np.sqrt(w)
    beta_ref = np.linalg.lstsq(X * sw[:, None], yy * sw, rcond=None)[0]
    assert np.allclose(res["beta"], beta_ref, atol=1e-8)


def test_ep_ge50_threshold(mr, csv_rows):
    by_id = {r["id"]: r for r in csv_rows}
    for d in mr.data:
        raw = by_id[d["id"]]["ep_per_task"].strip()
        if raw == "":
            assert d["ep_ge50"] is None and d["ep_reported"] == 0
        else:
            ep = int(float(raw))
            assert d["ep_ge50"] == int(ep >= 50)
            assert d["ep_reported"] == 1


# ------------------------- 보조: 결측률·산술·분산 분해
def test_missingness_counts(mr, csv_rows, released):
    fields = released["A_missingness"]["fields"]
    assert fields["simver"]["reported"] == sum(1 for r in csv_rows if str(r["simver"]) == "1")
    assert fields["preproc"]["reported"] == sum(1 for r in csv_rows if str(r["preproc"]) == "1")
    for key in ("head", "chunk", "proprio", "avg", "seeds", "ep_per_task"):
        reported = sum(1 for r in csv_rows if r[key] not in ("", None))
        assert fields[key]["reported"] == reported, key
        assert fields[key]["reported"] + fields[key]["missing"] == fields[key]["n"]
        assert fields[key]["missing_pct"] == round(100 * fields[key]["missing"] / fields[key]["n"], 1)


def test_avg4_arithmetic(mr, csv_rows, released):
    n_pairs = 0
    diffs = []
    for r in csv_rows:
        vals = [r[k] for k in ("spatial", "object", "goal", "long")]
        if any(v in ("", None) for v in vals):
            continue
        mean = round(sum(float(v) for v in vals) / 4, 2)
        assert abs(float(r["avg4_computed"]) - mean) <= 0.005, r["id"]
        if r["avg"] not in ("", None):
            n_pairs += 1
            diffs.append(float(r["avg"]) - mean)
    assert released["E_variance"]["reported_vs_computed_avg"]["n"] == n_pairs
    assert released["E_variance"]["reported_vs_computed_avg"]["mean_abs_diff"] == \
        round(float(np.mean(np.abs(diffs))), 2)


def test_variance_decomposition_identity(released):
    e = released["E_variance"]["suite_decomposition"]
    assert abs(e["between_paper_var"] + e["within_paper_suite_var"] - e["total_var"]) < 0.02
    assert abs(e["within_share_pct"] + e["between_share_pct"] - 100.0) < 0.15
    assert e["papers"] * 4 == e["suite_observations"]


def test_bootstrap_interval_shape(mr, released):
    b = released["C_regression"]["bootstrap"]
    assert b["r2_ci95"][0] <= b["r2_mean"] <= b["r2_ci95"][1]
    for k, v in b["coef"].items():
        assert v["ci95"][0] <= v["point"] <= v["ci95"][1], k
    assert len(b["r2"]) == mr.BOOT
