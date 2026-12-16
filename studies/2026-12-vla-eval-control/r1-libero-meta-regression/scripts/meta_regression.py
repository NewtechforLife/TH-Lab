"""메타회귀·결측 감사·분산 분해 (numpy/scipy 전용).

실행: python3 meta_regression.py
입력: ../vla_60plus_extraction.csv, ../sources/citation_audit.json
비교: ../meta_regression_results_32papers.json (32편 기준선, 존재 시)
출력: ../meta_regression_results.json, ../meta_regression_results.out

분석 항목
 A. 누락률(Missingness Audit) — 필드별 기재 편수/비율, 연도별
 B. 인용 오류·출처 불일치율 — 표 수준(488편·5,822행) 산술 불일치, 표준 모델 값 드리프트
 C. 단변량 R² 및 다변량 OLS/WLS, 부트스트랩 95% CI
 D. R² 분해(프로토콜 블록 vs 모델 블록, LMG/Shapley, 전체 부분집합 평균)
 E. 분산 분해(suite 간 vs 논문 간) 및 보고 평균-계산 평균 일치도
"""
import csv, itertools, json, math, statistics
from pathlib import Path

import numpy as np
from scipy import stats

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "sources"
OUT_JSON = BASE / "meta_regression_results.json"
OUT_TXT = BASE / "meta_regression_results.out"
RNG = np.random.default_rng(20261215)
BOOT = 10000

CSV_NAME = "vla_60plus_extraction.csv"
rows = list(csv.DictReader((BASE / CSV_NAME).open(encoding="utf-8")))
BASE_JSON = BASE / "meta_regression_results_32papers.json"


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def fint(x):
    v = fnum(x)
    return int(v) if v is not None else None


# ---------- 액션 헤드 라벨의 정규 매핑 ----------
# 2026-12-15 감사에서 l1_regression(4편, 완전사례 3편)이 "이산 헤드"로 잘못
# 분류된 것이 드러나 원자료의 라벨을 regression으로 바로잡았다. 반대로
# discrete_diffusion(2508.20072, Discrete Diffusion VLA)은 이산 토큰 확산
# 헤드이므로 프로토콜 4.1(prisma_protocol_and_screening.md:145)의 정의와
# R2 변경 기록(:206 "연속 헤드 플래그에는 포함되지 않도록 분리")에 따라
# 이산으로 둔다. 아래 매핑은 이전 라벨이 다시 들어와도 조용히 반대편으로
# 가지 않도록 남겨 둔다.
CONTINUOUS_HEADS = {"flow_matching", "diffusion", "regression", "l1_regression"}
DISCRETE_HEADS = {"discrete_token", "autoregressive", "discrete_diffusion"}
HEAD_RECODE = {"l1_regression": "regression", "discrete_diffusion": "discrete_diffusion"}


def is_continuous(head: str) -> int:
    """1 if the action head emits continuous actions, 0 if discrete.

    An unknown non-empty label raises instead of defaulting to discrete: the old
    membership test quietly coded every unlisted label as discrete, which is how
    three papers ended up in the wrong level of a factor that carries the paper's
    main architectural claim.
    """
    label = (head or "").strip()
    if label == "":
        return 0
    label = HEAD_RECODE.get(label, label)
    if label in CONTINUOUS_HEADS | DISCRETE_HEADS:
        return int(label in CONTINUOUS_HEADS)
    raise ValueError("unmapped action-head label %r: classify it as continuous or discrete" % label)


FIELDS = [
    ("params_b", "파라미터 수"), ("backbone", "백본"), ("head", "액션 헤드"),
    ("chunk", "액션 청크 크기"), ("ep_per_task", "태스크당 에피소드 수"), ("seeds", "시드 수"),
    ("max_steps", "최대 에피소드 길이"), ("preproc", "이미지 전처리 명시"), ("simver", "시뮬레이터 버전 명시"),
    ("proprio", "고유수용감각 사용"), ("wrist", "손목 카메라 사용"), ("ft", "학습 방식(single/multi-task)"),
    ("spatial", "LIBERO-Spatial"), ("object", "LIBERO-Object"), ("goal", "LIBERO-Goal"),
    ("long", "LIBERO-Long"), ("avg", "LIBERO 평균"), ("simpler", "SIMPLER 평균"),
    ("calvin", "CALVIN 평균"),
]

# ---------- A. 누락률 ----------
BOOL_FIELDS = {"preproc", "simver"}   # 1=명시, 0=미명시로 코딩된 이진 필드
miss = {}
for key, label in FIELDS:
    vals = [r[key] for r in rows]
    if key in BOOL_FIELDS:
        present = [v for v in vals if str(v) == "1"]
    else:
        present = [v for v in vals if v not in ("", None)]
    miss[key] = {"label": label, "n": len(vals), "reported": len(present),
                 "missing": len(vals) - len(present),
                 "missing_pct": round(100 * (len(vals) - len(present)) / len(vals), 1)}
by_year = {}
for r in rows:
    y = r["pub"][:4]
    d = by_year.setdefault(y, {"n": 0, "ep": 0, "seed": 0, "steps": 0, "params": 0, "env": 0, "prep": 0})
    d["n"] += 1
    for k, f in [("ep", "ep_per_task"), ("seed", "seeds"), ("steps", "max_steps"),
                 ("params", "params_b"), ("env", "simver"), ("prep", "preproc")]:
        if f in ("simver", "preproc"):
            d[k] += 1 if str(r[f]) == "1" else 0
        elif r[f] not in ("", None):
            d[k] += 1

# ---------- B. 인용·산술 감사 (표 수준) ----------
audit = json.loads((SRC / "citation_audit.json").read_text())
arith = audit["arithmetic"]
prov = {}
for k, v in audit["provenance"].items():
    prov[k] = {
        "citations": v["citations"], "match_canonical": v["match_canonical"],
        "match_pct": round(100 * v["match_canonical"] / v["citations"], 1) if v["citations"] else None,
        "distinct_value_sets": v["distinct_value_sets"],
        "canonical_values": v["canonical_values"],
        "value_in_primary_paper": v["value_in_primary_paper"],
        "top_variants": v["top_variants"],
        "primary_source": v["primary_source"],
    }
total_cites = sum(v["citations"] for v in prov.values())
total_match = sum(v["match_canonical"] for v in prov.values())

# ---------- C/D. 회귀 ----------
data = []
for r in rows:
    y = fnum(r["avg4_computed"])
    if y is None:
        continue
    yr, mo = int(r["pub"][:4]), int(r["pub"][5:7])
    params = fnum(r["params_b"])
    ep = fint(r["ep_per_task"])
    d = {
        "id": r["id"], "model": r["model"], "y": y,
        "year": yr + (mo - 1) / 12.0 - 2024.0,
        "year_v1": ((lambda t: int(t[0]) + (int(t[1]) - 1) / 12.0 - 2024.0)(
            (r.get("pub_v1") or r["pub"]).split("-")[:2])),
        "log_params": math.log(params) if params else None,
        "params_missing": 1 if params is None else 0,
        "ep_ge50": None if ep is None else int(ep >= 50),
        "ep_reported": 0 if ep is None else 1,
        "multitask": int(r["ft"] == "multi_task"),
        "ft_reported": 1 if r["ft"] not in ("", None) else 0,
        "proprio": None if r["proprio"] in ("", None) else fint(r["proprio"]),
        "proprio_missing": 1 if r["proprio"] in ("", None) else 0,
        "wrist": None if r["wrist"] in ("", None) else fint(r["wrist"]),
        "wrist_missing": 1 if r["wrist"] in ("", None) else 0,
        "steps_reported": 0 if r["max_steps"] in ("", None) else 1,
        "head_continuous": is_continuous(r["head"]),
        "head_raw": r["head"],
        "n_suites": sum(1 for k in ("spatial", "object", "goal", "long") if fnum(r[k]) is not None),
    }
    data.append(d)

n = len(data)
y = np.array([d["y"] for d in data], float)


def design(keys, ds):
    X = []
    for d in ds:
        row = [1.0]
        for k in keys:
            v = d.get(k) if isinstance(d, dict) else d.get(k)
            if v is None:
                v = float(np.nanmedian([x[k] for x in ds if x.get(k) is not None]))
            row.append(float(v))
        X.append(row)
    return np.array(X, float)


def ols(X, yy, w=None):
    if w is None:
        w = np.ones(len(yy))
    W = np.sqrt(w)[:, None]
    beta, *_ = np.linalg.lstsq(X * W, yy * W[:, 0], rcond=None)
    pred = X @ beta
    resid = yy - pred
    ss_res = float((w * resid ** 2).sum())
    ybar = float((w * yy).sum() / w.sum())
    ss_tot = float((w * (yy - ybar) ** 2).sum())
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    k = X.shape[1] - 1
    n_eff = len(yy)
    adj = 1 - (1 - r2) * (n_eff - 1) / (n_eff - k - 1) if n_eff - k - 1 > 0 else float("nan")
    return {"beta": beta.tolist(), "r2": r2, "adj_r2": adj, "n": n_eff, "k": k, "resid": resid}


PROT = ["year", "ep_ge50", "ep_reported", "multitask", "proprio", "wrist"]
MODEL = ["log_params", "head_continuous"]
COMPLETE = ["params_missing", "proprio_missing", "wrist_missing"]

MODEL_SETS = [("M1_protocol", PROT), ("M2_model", MODEL), ("M3_completeness", COMPLETE),
              ("M4_full", PROT + MODEL + COMPLETE),
              ("M5_parsimonious", ["year", "log_params", "proprio", "multitask", "ep_reported"])]

models = {}
for name, keys in [("M0_intercept", []), ("M1_protocol", PROT), ("M2_model", MODEL),
                   ("M3_completeness", COMPLETE), ("M4_full", PROT + MODEL + COMPLETE),
                   ("M5_parsimonious", ["year", "log_params", "proprio", "multitask", "ep_reported"])]:
    res = ols(design(keys, data), y)
    models[name] = {"predictors": keys, "beta": dict(zip(["const"] + keys, [round(b, 3) for b in res["beta"]])),
                    "r2": round(res["r2"], 3), "adj_r2": round(res["adj_r2"], 3), "n": res["n"], "k": res["k"]}

# WLS: 태스크당 에피소드 수를 정밀도 가중치로 (미기재는 10으로 대체)
w = np.array([50.0 if d["ep_ge50"] == 1 else 10.0 for d in data], float)
wls = ols(design(PROT + MODEL + COMPLETE, data), y, w=w)
models["M6_WLS_full"] = {"predictors": PROT + MODEL + COMPLETE, "weights": "episodes per task (missing->10)",
                         "beta": dict(zip(["const"] + PROT + MODEL + COMPLETE, [round(b, 3) for b in wls["beta"]])),
                         "r2": round(wls["r2"], 3), "adj_r2": round(wls["adj_r2"], 3), "n": wls["n"], "k": wls["k"]}

# 단변량 R²
uni = {}
for k in ["year", "ep_ge50", "ep_reported", "multitask", "steps_reported", "log_params",
          "params_missing", "head_continuous", "proprio", "proprio_missing", "wrist", "wrist_missing"]:
    res = ols(design([k], data), y)
    uni[k] = {"r2": round(res["r2"], 3), "beta": round(res["beta"][1], 3), "n": res["n"]}

# 블록 R² 및 LMG(2블록 순서 평균)
r2_p = models["M1_protocol"]["r2"]
r2_m = models["M2_model"]["r2"]
r2_c = models["M3_completeness"]["r2"]
r2_full = models["M4_full"]["r2"]
BLOCKS = {"protocol": PROT, "model": MODEL, "completeness": COMPLETE}
alone = {"protocol": r2_p, "model": r2_m, "completeness": r2_c}
def r2_of(keys):
    return ols(design(keys, data), y)["r2"]
def r2_of_ds(keys, ds, yy):
    return ols(design(keys, ds), yy)["r2"]


def lmg_shares(ds, yy, blocks=None):
    """LMG: average of the incremental R2 of each block over all orderings."""
    blocks = BLOCKS if blocks is None else blocks
    shares = {b: 0.0 for b in blocks}
    orders = list(itertools.permutations(blocks))
    for order in orders:
        prev, keyset = 0.0, []
        for b in order:
            keyset += blocks[b]
            cur = r2_of_ds(keyset, ds, yy)
            shares[b] += cur - prev
            prev = cur
    return {b: v / len(orders) for b, v in shares.items()}


def shapley_values(ds, yy, core=None):
    """Individual-variable Shapley values (weighted subset average).

    The weight of a coalition of size k is k!(n-k-1)!/n!, which is what makes the
    individual values sum to the R2 of the joint model (efficiency). An
    unweighted average over subsets does not have that property and, before
    2026-12-16, left the six values summing to 0.282 against a joint R2 of 0.289.
    """
    core = CORE if core is None else core
    n_core = len(core)
    sub = {}
    for k in range(len(core) + 1):
        for combo in itertools.combinations(core, k):
            sub[frozenset(combo)] = r2_of_ds(list(combo), ds, yy) if combo else 0.0
    out = {}
    for v in core:
        others = [c for c in core if c != v]
        tot = 0.0
        for k in range(len(others) + 1):
            w = math.factorial(k) * math.factorial(n_core - k - 1) / math.factorial(n_core)
            for combo in itertools.combinations(others, k):
                s = frozenset(combo)
                tot += w * (sub[frozenset(set(s) | {v})] - sub[s])
        out[v] = tot
    return out


lmg = {b: round(v, 3) for b, v in lmg_shares(data, y).items()}
lmg_block = {
    "blocks": {b: BLOCKS[b] for b in BLOCKS},
    "r2_alone": alone, "r2_full": r2_full,
    "lmg_shares": lmg,
    "lmg_sum_check": round(sum(lmg.values()), 3),
}

# 개별 변수 Shapley(부분집합 평균, 프로토콜+모델 10개 중 상위 6개로 제한)
CORE = ["year", "ep_reported", "multitask", "log_params", "head_continuous", "proprio"]
shap = {k: round(v, 3) for k, v in shapley_values(data, y).items()}

# 부트스트랩 (M4 파서모니 모형 계수 + R²)
boot = {"coef": {}, "r2": []}
Bkeys = ["year", "log_params", "proprio", "multitask", "ep_reported"]
assert models["M5_parsimonious"]["predictors"] == Bkeys
Bmat = design(Bkeys, data)
coef_samples = []
for _ in range(BOOT):
    idx = RNG.integers(0, n, n)
    Xb, yb = Bmat[idx], y[idx]
    try:
        beta, *_ = np.linalg.lstsq(Xb, yb, rcond=None)
    except np.linalg.LinAlgError:
        continue
    coef_samples.append(beta)
    pred = Xb @ beta
    ss_res = ((yb - pred) ** 2).sum()
    ss_tot = ((yb - yb.mean()) ** 2).sum()
    boot["r2"].append(1 - ss_res / ss_tot)
coef_samples = np.array(coef_samples)
for i, k in enumerate(["const"] + Bkeys):
    lo, hi = np.percentile(coef_samples[:, i], [2.5, 97.5])
    boot["coef"][k] = {"point": round(models["M5_parsimonious"]["beta"][k], 3),
                       "ci95": [round(float(lo), 3), round(float(hi), 3)]}
boot["r2_ci95"] = [round(float(np.percentile(boot["r2"], 2.5)), 3), round(float(np.percentile(boot["r2"], 97.5)), 3)]
boot["r2_mean"] = round(float(np.mean(boot["r2"])), 3)

# ---------- C-2. 영향력 진단(Cook's D) 및 민감도 재적합 ----------
Xb = Bmat
XtX_inv = np.linalg.pinv(Xb.T @ Xb)
beta_hat = np.linalg.lstsq(Xb, y, rcond=None)[0]
resid = y - Xb @ beta_hat
h = np.einsum("ij,jk,ik->i", Xb, XtX_inv, Xb)
p_ = Xb.shape[1]
sigma2 = float(resid @ resid) / (n - p_)
std_resid = resid / np.sqrt(sigma2 * np.clip(1 - h, 1e-9, None))
cook = (std_resid ** 2 / p_) * (h / np.clip(1 - h, 1e-9, None))
order = np.argsort(-cook)
influential = [
    {"id": data[i]["id"], "model": data[i]["model"], "y": round(data[i]["y"], 2),
     "cook_d": round(float(cook[i]), 3), "std_resid": round(float(std_resid[i]), 2)}
    for i in order[:5]
]
thr = 4.0 / n
keep = [i for i in range(n) if cook[i] <= thr]
d_sub = [data[i] for i in keep]
res_sub = ols(design(Bkeys, d_sub), np.array([d["y"] for d in d_sub], float))
sensitivity = {
    "rule": "Cook's D > 4/n 논문 제외 후 M5 재적합",
    "threshold": round(thr, 4),
    "excluded": [data[i]["id"] for i in range(n) if cook[i] > thr],
    "n_after": res_sub["n"],
    "r2_after": round(res_sub["r2"], 3),
    "beta_after": dict(zip(["const"] + Bkeys, [round(float(b), 3) for b in res_sub["beta"]])),
    "r2_before": models["M5_parsimonious"]["r2"],
    "beta_before": models["M5_parsimonious"]["beta"],
}

# ---------- G. 유계 종속변수: 로짓 변환 OLS 병행 ----------
def logit_scale(pct):
    """logit(y/100) for a percentage outcome in (0, 100)."""
    p = np.clip(np.asarray(pct, dtype=float) / 100.0, 1e-3, 1 - 1e-3)
    return np.log(p / (1.0 - p))


ylog = logit_scale(y)
y_mean = float(np.mean(y))
p_mean = y_mean / 100.0
logit_models = {}
for name, keys in MODEL_SETS:
    res = ols(design(keys, data), ylog)
    logit_models[name] = {"predictors": keys, "r2": round(res["r2"], 3),
                          "adj_r2": round(res["adj_r2"], 3), "n": res["n"], "k": res["k"]}
lmg_logit = {b: round(v, 3) for b, v in lmg_shares(data, ylog).items()}
shap_logit = {k: round(v, 3) for k, v in shapley_values(data, ylog).items()}


def marginal_pp(beta, p=p_mean):
    """d(pp)/dx of a logit coefficient evaluated at the mean outcome."""
    return beta * 100.0 * p * (1.0 - p)


logit_block = {
    "models": logit_models,
    "lmg": lmg_logit,
    "lmg_sum_check": round(sum(lmg_logit.values()), 3),
    "shapley": shap_logit,
    "marginal_pp_at_mean": {
        k: round(marginal_pp(v), 3)
        for k, v in dict(zip(["const"] + MODEL_SETS[-1][1],
                             ols(design(MODEL_SETS[-1][1], data), ylog)["beta"])).items()
        if k != "const"
    },
    "mean_level_pp": round(y_mean, 2),
    "y_distribution": {
        "mean": round(y_mean, 2),
        "median": round(float(np.median(y)), 2),
        "sd": round(float(np.std(y, ddof=1)), 2),
        "skew": round(float(stats.skew(y)), 2),
        "n_ge_95": int((y >= 95).sum()),
        "n_ge_90": int((y >= 90).sum()),
        "n_lt_70": int((y < 70).sum()),
    },
}

# ---------- H. 중앙값 대체 없이: 관측치/지시자 분리(3수준 코딩) ----------
def three_level(ds):
    out = []
    for d in ds:
        e = dict(d)
        e["proprio_yes"] = 1 if d["proprio"] == 1 else 0
        e["proprio_unk"] = 1 if d["proprio"] is None else 0
        e["wrist_yes"] = 1 if d["wrist"] == 1 else 0
        e["wrist_unk"] = 1 if d["wrist"] is None else 0
        e["ep50_yes"] = 1 if d["ep_ge50"] == 1 else 0
        e["ep_unk"] = 1 if d["ep_ge50"] is None else 0
        e["logp_obs"] = d["log_params"] if d["log_params"] is not None else 0.0
        out.append(e)
    return out


d3 = three_level(data)
PROT3 = ["year", "ep50_yes", "ep_unk", "multitask", "proprio_yes", "proprio_unk", "wrist_yes", "wrist_unk"]
MODEL3 = ["logp_obs", "params_missing", "head_continuous"]
BLOCKS3 = {"protocol": PROT3, "model": MODEL3}
models3 = {}
for name, keys in [("M7_protocol3", PROT3), ("M8_model3", MODEL3), ("M9_full3", PROT3 + MODEL3)]:
    res = ols(design(keys, d3), y)
    models3[name] = {"predictors": keys, "r2": round(res["r2"], 3),
                     "adj_r2": round(res["adj_r2"], 3),
                     "beta": dict(zip(["const"] + keys, [round(b, 3) for b in res["beta"]])),
                     "n": res["n"], "k": res["k"]}
lmg3 = {b: round(v, 3) for b, v in lmg_shares(d3, y, BLOCKS3).items()}

# 완전관측 논문(모든 공변량이 실제로 관측됨)과 EPV
obs_all = [i for i, d in enumerate(data)
           if d["log_params"] is not None and d["proprio"] is not None
           and d["wrist"] is not None]
obs_all_eps = [i for i in obs_all if data[i]["ep_ge50"] is not None]
d_obs = [data[i] for i in obs_all]
y_obs = np.array([d["y"] for d in d_obs], float)
complete_case = {
    "definition": "log parameter count, proprioception and wrist camera all observed",
    "n": len(d_obs),
    "n_with_episodes": len(obs_all_eps),
    "ids": [d["id"] for d in d_obs],
    "r2_M5": round(r2_of_ds(["year", "log_params", "proprio", "multitask", "ep_reported"], d_obs, y_obs), 3),
    "lmg": {b: (0.0 if abs(v) < 5e-4 else round(v, 3)) for b, v in lmg_shares(d_obs, y_obs).items()},
}
# 크기 효과는 "파라미터 수를 보고한 논문" 안에서만 식별된다
report_params = [d for d in data if d["log_params"] is not None]
y_rep = np.array([d["y"] for d in report_params], float)
X_rep = design(["log_params", "head_continuous"], report_params)
res_rep = ols(X_rep, y_rep)
XtX_inv_rep = np.linalg.pinv(X_rep.T @ X_rep)
resid_rep = y_rep - X_rep @ res_rep["beta"]
sigma2_rep = float(resid_rep @ resid_rep) / (len(y_rep) - X_rep.shape[1])
se_rep = np.sqrt(np.diag(sigma2_rep * XtX_inv_rep))
t_rep = res_rep["beta"] / se_rep
params_subgroup = {
    "n": len(report_params),
    "beta_log_params": round(float(res_rep["beta"][1]), 3),
    "se": round(float(se_rep[1]), 3),
    "t": round(float(t_rep[1]), 2),
    "p": round(float(2 * (1 - stats.t.cdf(abs(t_rep[1]), len(y_rep) - X_rep.shape[1]))), 3),
    "beta_head_continuous": round(float(res_rep["beta"][2]), 3),
    "r2": round(res_rep["r2"], 3),
}
impute = {}
for key in ["log_params", "proprio", "wrist", "ep_ge50"]:
    obs = sum(1 for d in data if d[key] is not None)
    impute[key] = {"observed": obs, "imputed": n - obs,
                   "imputed_pct": round(100 * (n - obs) / n, 1)}
obs_block = {
    "median_imputation": impute,
    "multitask_filled_with_zero": sum(1 for r in rows if r["ft"] in ("", None)),
    "models_three_level": models3,
    "lmg_three_level": lmg3,
    "lmg_sum_check": round(sum(lmg3.values()), 3),
    "complete_case": complete_case,
    "epv_full_model": round(n / 11.0, 2),
    "epv_complete_case": round(len(d_obs) / 11.0, 2),
    "params_reporting_subgroup": params_subgroup,
}

# ---------- I. LMG 민감도: 전체 / DLR 제외 / Cook 상위 5 제외 / 천장(y<95) 제외 ----------
subsets = {
    "full": list(range(n)),
    "drop_DLR": [i for i in range(n) if data[i]["id"] != "2511.19528"],
    "drop_cook_top5": [i for i in range(n) if i not in set(order[:5].tolist())],
    "drop_y_ge_95": [i for i in range(n) if data[i]["y"] < 95],
}
lmg_sens = {}
for name, idxs in subsets.items():
    ds_sub = [data[i] for i in idxs]
    yy_sub = np.array([d["y"] for d in ds_sub], float)
    lmg_sens[name] = {
        "n": len(ds_sub),
        "mean_y": round(float(np.mean(yy_sub)), 2),
        "r2": {k: round(r2_of_ds(keys, ds_sub, yy_sub), 3) for k, keys in MODEL_SETS},
        "lmg": {b: round(v, 3) for b, v in lmg_shares(ds_sub, yy_sub).items()},
        "lmg_logit": {b: round(v, 3) for b, v in lmg_shares(ds_sub, logit_scale(yy_sub)).items()},
    }
# 계수 부호의 스펙 의존성 (M1 / M4 / M5 / 로짓 M5)
sign_specs = {
    "M1_protocol": models["M1_protocol"]["beta"],
    "M4_full": models["M4_full"]["beta"],
    "M5_parsimonious": models["M5_parsimonious"]["beta"],
    "M5_logit": dict(zip(["const"] + MODEL_SETS[-1][1],
                         [round(float(b), 3) for b in ols(design(MODEL_SETS[-1][1], data), ylog)["beta"]])),
}
sign_block = {}
for var in ["proprio", "log_params", "ep_reported", "multitask", "head_continuous"]:
    vals = {spec: betas.get(var) for spec, betas in sign_specs.items() if var in betas}
    if vals:
        sign_block[var] = vals
lmg_sensitivity = {"subsets": lmg_sens, "coefficient_signs": sign_block}

# ---------- J. 연도 공변량의 버전 규칙 민감도 ----------
# 2026-12-16 전수 재추출에서 `pub`을 프로토콜대로 최신 버전 기준으로 바로잡자
# (27편 변경) 연도 계수가 커졌다. 최신 버전 연도는 "더 최근 연구"와 "나중에
# 개정된 논문"이 섞인 값이라, 첫 투고(v1) 연도로 같은 모형을 다시 적합해
# 결론이 규칙 선택에 얼마나 기대는지 남긴다.
def with_year(key):
    out = []
    for d in data:
        e = dict(d)
        e["year"] = e[key]
        out.append(e)
    return out


d_v1 = with_year("year_v1")
d_v2 = with_year("year")
year_rule = {
    "definition": {
        "latest": "arXiv 최신 버전 updated 연·월 (프로토콜 4.1)",
        "v1": "첫 투고(published) 연·월",
    },
    "changed_papers": sum(1 for r in rows if (r.get("pub_v1") or r["pub"]) != r["pub"]),
    "models": {},
    "lmg": {},
    "shapley": {},
}
for tag, ds in (("latest", d_v2), ("v1", d_v1)):
    yy = np.array([d["y"] for d in ds], float)
    m1 = ols(design(PROT, ds), yy)
    m5 = ols(design(["year", "log_params", "proprio", "multitask", "ep_reported"], ds), yy)
    yr_r2 = ols(design(["year"], ds), yy)["r2"]
    lmg_here = lmg_shares(ds, yy)
    shap_here = shapley_values(ds, yy)
    year_rule["models"][tag] = {
        "M1_protocol_r2": round(m1["r2"], 3),
        "M1_year_beta": round(float(m1["beta"][1]), 2),
        "M5_r2": round(m5["r2"], 3),
        "M5_year_beta": round(float(m5["beta"][1]), 2),
        "year_univariate_r2": round(yr_r2, 3),
        "corr_year_v1_latest": None,
    }
    year_rule["lmg"][tag] = {b: round(v, 3) for b, v in lmg_here.items()}
    year_rule["shapley"][tag] = {k: round(v, 3) for k, v in shap_here.items()}
year_rule["corr_year_rules"] = round(float(np.corrcoef(
    [d["year"] for d in d_v2], [d["year"] for d in d_v1])[0, 1]), 3)
for tag in year_rule["models"]:
    year_rule["models"][tag].pop("corr_year_v1_latest", None)

# ---------- E. 분산 분해 ----------
suite_rows, paper_means, within_sd = [], [], []
for r in rows:
    vals = [fnum(r[k]) for k in ("spatial", "object", "goal", "long")]
    if None in vals:
        continue
    suite_rows += vals
    paper_means.append(statistics.mean(vals))
    within_sd.append(statistics.pstdev(vals))
grand = statistics.mean(paper_means)
between_var = statistics.pvariance(paper_means) if len(paper_means) > 1 else 0
within_var = statistics.mean([v ** 2 for v in within_sd])
tot_var = between_var + within_var
var_decomp = {
    "papers": len(paper_means), "suite_observations": len(suite_rows),
    "grand_mean": round(grand, 2),
    "between_paper_var": round(between_var, 2), "within_paper_suite_var": round(within_var, 2),
    "total_var": round(tot_var, 2),
    "within_share_pct": round(100 * within_var / tot_var, 1),
    "between_share_pct": round(100 * between_var / tot_var, 1),
    "mean_within_paper_sd": round(statistics.mean(within_sd), 2),
    "max_within_paper_sd": round(max(within_sd), 2),
    "sd_between_paper_means": round(math.sqrt(between_var), 2),
}

# 보고 평균 vs 계산 평균
pairs = [(fnum(r["avg"]), fnum(r["avg4_computed"])) for r in rows if fnum(r["avg"]) and fnum(r["avg4_computed"])]
diff = [a - b for a, b in pairs]
arith_coded = {
    "n": len(pairs), "mean_abs_diff": round(statistics.mean([abs(d) for d in diff]), 2),
    "max_abs_diff": round(max(abs(d) for d in diff), 2),
    "n_over_0.5": sum(1 for d in diff if abs(d) > 0.5),
    "corr": round(float(np.corrcoef([a for a, _ in pairs], [b for _, b in pairs])[0, 1]), 3),
}

# 에피소드 수 vs 점수(기재 논문만)
ep_pairs = [(fint(r["ep_per_task"]), fnum(r["avg4_computed"])) for r in rows
            if fint(r["ep_per_task"]) and fnum(r["avg4_computed"])]
ep_stats = {"n": len(ep_pairs)}
if len(ep_pairs) > 2:
    xs, ys = zip(*ep_pairs)
    ep_stats.update({"spearman_rho": round(float(stats.spearmanr(xs, ys).statistic), 3),
                     "p_value": round(float(stats.spearmanr(xs, ys).pvalue), 3)})

result = {
    "generated_at": "2026-12-16",
    "sample": {"papers_coded": len(rows), "papers_with_4suite_avg": n,
               "by_year": {y: sum(1 for r in rows if r["pub"][:4] == y) for y in sorted({r["pub"][:4] for r in rows})}},
    "A_missingness": {"fields": miss, "by_year": by_year},
    "B_citation_audit": {
        "corpus_papers_scanned": audit["papers_scanned"],
        "papers_with_libero_suite_table": audit["papers_with_libero_suite_table"],
        "arithmetic": {"tables": arith["tables_checked"], "rows": arith["rows_checked"],
                       "mismatch_rows": arith["mismatch"],
                       "mismatch_pct": round(100 * arith["mismatch"] / arith["rows_checked"], 1)},
        "provenance": prov,
        "total_citations": total_cites, "total_canonical": total_match,
        "canonical_rate_pct": round(100 * total_match / total_cites, 1),
        "models_without_primary_paper_values": [k for k, v in prov.items() if not v["value_in_primary_paper"]],
    },
    "C_regression": {"models": models, "univariate_r2": uni, "bootstrap": boot,
                     "influence": {"cooks_threshold": round(thr, 4), "top5": influential},
                     "sensitivity": sensitivity},
    "D_r2_decomposition": {"blocks": lmg_block, "shapley": shap, "n": n},
    "G_logit": logit_block,
    "H_observed_vs_imputed": obs_block,
    "I_lmg_sensitivity": lmg_sensitivity,
    "J_year_rule_sensitivity": year_rule,
    "E_variance": {"suite_decomposition": var_decomp, "reported_vs_computed_avg": arith_coded,
                   "episodes_vs_score": ep_stats},
}

OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=1))

lines = []
P = lines.append
P("=" * 78)
P("VLA 메타회귀·결측 감사 결과 (2026-12-16, 72편 전수 재추출 반영)")
P("=" * 78)
P(f'코딩 논문 {len(rows)}편 / LIBERO 4-suite 평균 보유 {n}편')
P("")
P("[A] 누락률(Missingness)")
for k, v in miss.items():
    P(f'  {v["label"]:24s} 기재 {v["reported"]:2d}/{v["n"]}  누락 {v["missing_pct"]:5.1f}%')
P("")
P("[A-2] 연도별 기재 편수")
for yr, d in sorted(by_year.items()):
    P(f'  {yr}: n={d["n"]:2d} ep={d["ep"]:2d} seed={d["seed"]:2d} steps={d["steps"]:2d} params={d["params"]:2d} env={d["env"]:2d} prep={d["prep"]:2d}')
P("")
P("[B] 인용·산술 감사 (표 수준)")
P(f'  스캔 논문 {audit["papers_scanned"]}편 중 LIBERO 4-suite 표 보유 {audit["papers_with_libero_suite_table"]}편')
P(f'  산술 불일치: {arith["mismatch"]}/{arith["rows_checked"]} 행 = {100*arith["mismatch"]/arith["rows_checked"]:.1f}%')
P(f'  표준 모델 인용 {total_cites}건 중 1차 값과 일치 {total_match}건 = {100*total_match/total_cites:.1f}%')
for k, v in sorted(prov.items(), key=lambda x: -x[1]["citations"]):
    P(f'   {k:12s} 인용 {v["citations"]:4d}  일치 {v["match_pct"]:5.1f}%  서로 다른 값조합 {v["distinct_value_sets"]:3d}  '
      f'1차논문수록={v["value_in_primary_paper"]}')
P("")
P("[C] 회귀 모형")
for name, m in models.items():
    P(f'  {name:18s} R2={m["r2"]:.3f} adjR2={m["adj_r2"]:.3f} n={m["n"]} k={m["k"]}')
    P(f'      beta: {m["beta"]}')
P("  단변량 R2:")
for k, v in sorted(uni.items(), key=lambda x: -x[1]["r2"]):
    P(f'    {k:18s} R2={v["r2"]:.3f} beta={v["beta"]}')
P(f'  부트스트랩(M5) R2 mean={boot["r2_mean"]:.3f} 95%CI={boot["r2_ci95"]}')
for k, v in boot["coef"].items():
    P(f'    {k:14s} beta={v["point"]:+.3f} 95%CI=[{v["ci95"][0]:+.3f}, {v["ci95"][1]:+.3f}]')
P("  영향력 상위 5편(Cook's D):")
for r in influential:
    P(f'    {r["id"]:12s} {r["model"][:26]:26s} y={r["y"]:6.2f} D={r["cook_d"]:.3f} z={r["std_resid"]:+.2f}')
P(f'  민감도(M5, Cook D>{thr:.4f} 제외): n={sensitivity["n_after"]} R2={sensitivity["r2_after"]:.3f} '
  f'beta={sensitivity["beta_after"]}')
P("")
P("[D] R2 분해")
for k, v in lmg_block.items():
    P(f'  {k:36s} {v}')
P("  Shapley(개별 변수):")
for k, v in sorted(shap.items(), key=lambda x: -x[1]):
    P(f'    {k:18s} {v:+.3f}')
P("")
P("[G] 로짓 변환 OLS (유계 종속변수 [0,100]%) 병행")
P(f'  y: 평균 {logit_block["y_distribution"]["mean"]} 중앙값 {logit_block["y_distribution"]["median"]} '
  f'왜도 {logit_block["y_distribution"]["skew"]} y>=95 {logit_block["y_distribution"]["n_ge_95"]}/{n}')
for name, m in logit_models.items():
    P(f'  {name:18s} R2(logit)={m["r2"]:.3f} adj={m["adj_r2"]:.3f}')
P(f'  LMG(logit)={lmg_logit}  sum={logit_block["lmg_sum_check"]}')
P(f'  Shapley(logit)={shap_logit}')
P(f'  M5 평균수준 pp/단위={logit_block["marginal_pp_at_mean"]}')
P("")
P("[H] 중앙값 대체 없이(3수준 코딩)")
P(f'  대체 실태: {impute}')
P(f'  ft 공란을 0으로 채운 편수: {obs_block["multitask_filled_with_zero"]}')
for name, m in models3.items():
    P(f'  {name:16s} R2={m["r2"]:.3f} adj={m["adj_r2"]:.3f} k={m["k"]}')
P(f'  LMG(3수준)={lmg3}')
P(f'  완전관측 n={complete_case["n"]} M5 R2={complete_case["r2_M5"]} LMG={complete_case["lmg"]} EPV={obs_block["epv_complete_case"]}')
P(f'  파라미터 보고군 n={params_subgroup["n"]} beta(log_params)={params_subgroup["beta_log_params"]} '
  f'(t={params_subgroup["t"]}, p={params_subgroup["p"]})')
P("")
P("[I] LMG 민감도")
for name, s in lmg_sens.items():
    P(f'  {name:16s} n={s["n"]:2d} mean={s["mean_y"]:6.2f} R2={s["r2"]}')
    P(f'      lmg={s["lmg"]}  lmg_logit={s["lmg_logit"]}')
P(f'  계수 부호 스펙별: {sign_block}')
P("")
P("[E] 분산 분해")
for k, v in var_decomp.items():
    P(f'  {k:28s} {v}')
P(f'  보고평균 vs 계산평균: {arith_coded}')
P(f'  에피소드 수 vs 점수: {ep_stats}')
# ---------- F. 32편 기준선 대비 변화 ----------
cmp_lines = []
if BASE_JSON.exists():
    b = json.loads(BASE_JSON.read_text())
    def g(d, *keys, default=None):
        cur = d
        for k in keys:
            if not isinstance(cur, dict) or k not in cur:
                return default
            cur = cur[k]
        return cur
    comp = {
        "baseline_papers_coded": g(b, "sample", "papers_coded"),
        "baseline_complete_cases": g(b, "sample", "papers_with_4suite_avg"),
        "current_papers_coded": len(rows),
        "current_complete_cases": n,
        "missingness_delta_pct": {
            k: round(miss[k]["missing_pct"] - g(b, "A_missingness", "fields", k, "missing_pct"), 1)
            for k in miss if g(b, "A_missingness", "fields", k, "missing_pct") is not None},
        "r2_delta": {k: round(models[k]["r2"] - g(b, "C_regression", "models", k, "r2"), 3)
                     for k in models if g(b, "C_regression", "models", k, "r2") is not None},
        "adj_r2_delta": {k: round(models[k]["adj_r2"] - g(b, "C_regression", "models", k, "adj_r2"), 3)
                         for k in models if g(b, "C_regression", "models", k, "adj_r2") is not None},
        "beta_delta_M4": {k: round(models["M4_full"]["beta"][k] - g(b, "C_regression", "models", "M4_full", "beta", k), 3)
                          for k in models["M4_full"]["beta"]
                          if g(b, "C_regression", "models", "M4_full", "beta", k) is not None},
        "beta_delta_M5": {k: round(models["M5_parsimonious"]["beta"][k] - g(b, "C_regression", "models", "M5_parsimonious", "beta", k), 3)
                          for k in models["M5_parsimonious"]["beta"]
                          if g(b, "C_regression", "models", "M5_parsimonious", "beta", k) is not None},
        "lmg_baseline": g(b, "D_r2_decomposition", "blocks", "lmg_shares"),
        "lmg_current": lmg,
        "lmg_alone_baseline": g(b, "D_r2_decomposition", "blocks", "r2_alone"),
        "lmg_alone_current": alone,
        "variance_baseline": {k: g(b, "E_variance", "suite_decomposition", k) for k in
                              ("papers", "within_share_pct", "between_share_pct", "total_var", "grand_mean")},
        "variance_current": {k: var_decomp[k] for k in
                             ("papers", "within_share_pct", "between_share_pct", "total_var", "grand_mean")},
        "boot_r2_baseline": [g(b, "C_regression", "bootstrap", "r2_mean"), g(b, "C_regression", "bootstrap", "r2_ci95")],
        "boot_r2_current": [boot["r2_mean"], boot["r2_ci95"]],
        "arith_baseline": g(b, "E_variance", "reported_vs_computed_avg"),
        "arith_current": arith_coded,
    }
    result["F_baseline_comparison"] = comp
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=1))
    cmp_lines += ["", "[F] 32편 기준선 대비 변화",
                  f'  코딩 {comp["baseline_papers_coded"]}편(완전사례 {comp["baseline_complete_cases"]}) → '
                  f'{comp["current_papers_coded"]}편(완전사례 {comp["current_complete_cases"]})',
                  f'  R2 변화: {comp["r2_delta"]}',
                  f'  adjR2 변화: {comp["adj_r2_delta"]}',
                  f'  M4 계수 변화: {comp["beta_delta_M4"]}',
                  f'  M5 계수 변화: {comp["beta_delta_M5"]}',
                  f'  LMG(32편)={comp["lmg_baseline"]}  LMG(현재)={comp["lmg_current"]}',
                  f'  단독 R2(32편)={comp["lmg_alone_baseline"]}  단독 R2(현재)={comp["lmg_alone_current"]}',
                  f'  분산분해(32편)={comp["variance_baseline"]}',
                  f'  분산분해(현재)={comp["variance_current"]}',
                  f'  부트스트랩 R2(32편)={comp["boot_r2_baseline"]}  (현재)={comp["boot_r2_current"]}',
                  f'  보고평균-계산평균(32편)={comp["arith_baseline"]}  (현재)={comp["arith_current"]}',
                  f'  결측률 변화(%p): {comp["missingness_delta_pct"]}']
else:
    result["F_baseline_comparison"] = None
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=1))

OUT_TXT.write_text("\n".join(lines + cmp_lines) + "\n")
print("\n".join(lines))
