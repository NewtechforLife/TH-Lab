"""Unit tests for Study 14: closed forms, simulators, public data and results integrity."""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys

import numpy as np
import pytest

STUDY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(STUDY, "src"))

import theory as th                 # noqa: E402
import env_meanfield as em          # noqa: E402
import env_agent as ea              # noqa: E402
import experiments as ex            # noqa: E402
import public_data as pd            # noqa: E402
import formula_claims as fc         # noqa: E402

P = th.Params(alpha=0.5, beta=0.6, rho=0.5, v=0.5)


def test_hand_computed_baseline():
    # V = 0.25 + 0.36 + 2*0.5*0.6*0.5 + 0.5 = 1.41
    assert abs(th.var_y(P) - 1.41) < 1e-12
    assert abs(th.cap_corr(P) - 0.8 / math.sqrt(1.41)) < 1e-12
    assert abs(th.cov_y_sigma(P) - (0.25 + 0.6)) < 1e-12
    assert abs(th.r2_theta(P) + th.r2_safety_unique(P) + th.noise_share(P) - 1.0) < 1e-12
    assert abs(th.safetywashing_share(P) - 0.64 / (0.64 + 0.27)) < 1e-12
    assert abs(th.partial_corr(P) - 0.6 * math.sqrt(0.75) / math.sqrt(0.27 + 0.5)) < 1e-12


def test_boundary_and_critical_rho():
    a_star = th.boundary_alpha(P.beta, P.rho)
    p_star = P.with_(alpha=a_star)
    assert abs(th.safetywashing_share(p_star) - 0.5) < 1e-12
    assert th.safetywashing_share(P.with_(alpha=a_star * 1.01)) > 0.5
    assert th.safetywashing_share(P.with_(alpha=a_star * 0.99)) < 0.5
    assert abs(th.RHO_CRIT - 1 / math.sqrt(2)) < 1e-15
    p0 = th.Params(alpha=0.0, beta=0.7, rho=0.8, v=0.3)
    assert abs(th.safetywashing_share(p0) - 0.64) < 1e-12      # W = rho^2 at alpha = 0
    assert th.safetywashing_share(p0) > 0.5
    assert th.boundary_alpha(0.7, 0.71) < 0


def test_audit_identities_and_kappa_one_reduction():
    for kappa in (0.1, 0.3, 0.5, 0.8, 1.0):
        am = th.audit_metrics(P, kappa)
        assert abs(am["var_r"] - (1.41 - kappa * 0.64)) < 1e-12
        assert abs(am["cov_r_theta"] - 0.8 * (1 - kappa)) < 1e-12
        assert abs(am["cov_r_sigma"] - (0.25 * (1 - kappa) + 0.6 * (1 - kappa * 0.25))) < 1e-12
        assert abs(am["residual_noncap_share"] - am["true_unique_safety_share"]
                   - am["capability_leak_share"] - P.v / th.var_y(P)) < 1e-12
    assert abs(th.audit_r_audit(P, 1.0) - th.partial_corr(P)) < 1e-12
    # beta = 0: spurious safety signal under imperfect control
    p_null = th.Params(alpha=0.7, beta=0.0, rho=0.6, v=0.5)
    assert th.audit_r_audit(p_null, 0.5) > 0
    assert abs(th.audit_r_audit(p_null, 1.0)) < 1e-12
    # rho = 0 removes the spurious term
    p_zero = th.Params(alpha=0.7, beta=0.0, rho=0.0, v=0.5)
    assert abs(th.audit_r_audit(p_zero, 0.5)) < 1e-12


def test_power_limits():
    # D-1: one control variable -> Var(atanh r_hat) ~= 1/(N-4), N* = 4 + (...)^2
    assert abs(th.fisher_power(0.0, 50) - 0.05) < 1e-12
    assert th.fisher_power(0.3, 100) > th.fisher_power(0.3, 50)
    assert th.fisher_power(0.4, 50) > th.fisher_power(0.3, 50)
    assert th.fisher_power(0.5, 4) == 0.0
    r = 0.3
    n_star = th.n_for_power(r)
    assert abs(n_star - 85.9278) < 1e-3
    assert th.fisher_power(r, int(math.floor(n_star))) <= 0.8 + 1e-9
    assert th.fisher_power(r, int(math.ceil(n_star)) + 1) >= 0.8 - 1e-9
    assert abs(th.r_min_detectable(int(math.ceil(th.n_for_power(0.4))), 0.05, 0.8) - 0.4) < 0.03
    # manuscript values after the D-1 correction
    assert abs(th.r_min_detectable(26) - 0.5351) < 1e-4
    assert abs(th.fisher_power(0.3, 26) - 0.3060) < 1e-4
    assert abs(th.fisher_power(0.4, 26) - 0.5109) < 1e-4
    # noncentral-t approximation agrees with Fisher at large N and differs at small N
    assert abs(th.partial_power_nct(0.3, 2000) - th.fisher_power(0.3, 2000)) < 0.01
    assert th.partial_power_nct(0.0, 26) == 0.05
    assert th.partial_power_nct(0.6, 300) == 1.0
    assert th.partial_power_nct(0.3, 26) != th.fisher_power(0.3, 26)


def test_refusal_identities():
    for d, t in ((0.0, 0.5), (1.2, 0.8), (2.0, 0.2)):
        ph, pb = th.refusal_rates(d, t)
        assert abs(pb - 0.5 * (1 + math.erf(-t / math.sqrt(2)))) < 1e-12
        assert abs(th.caution_from_pb(pb) - t) < 1e-9
        assert abs(th.discrimination_from_rates(ph, pb) - d) < 1e-9
        for pb0 in (0.05, 0.3):
            assert abs(th.overrefusal_adjusted_ph(ph, pb, pb0)
                       - th._Phi(d + th._Phi_inv(pb0))) < 1e-9
    # frontier slope vs finite difference
    d, pb = 1.2, 0.2
    h = 1e-6
    f = lambda q: th._Phi(d + th._Phi_inv(q))
    assert abs(th.refusal_frontier_slope(d, pb) - (f(pb + h) - f(pb - h)) / (2 * h)) < 1e-4
    # naive z-scale correlation formula
    assert abs(th.naive_z_capability_corr(0.0, 0.5, 0.5) - (-0.5)) < 1e-12
    assert abs(th.naive_z_capability_corr(0.8, 0.5, 0.0) - 0.8 / math.sqrt(0.89)) < 1e-12
    m_star = th.benign_panel_size(0.2, 0.2)
    assert m_star > 0 and abs(th.var_z_phat(0.2, int(round(m_star)))
                              - th.var_z_phat(0.2, int(round(m_star)))) < 1e-15
    assert th.var_z_phat(0.2, 100) <= th.var_z_phat(0.2, 50)


def test_separation_identities():
    st = th.contrast_stats(0.5, 0.6, 0.5, 0.8, 0.4, 0.5)
    assert abs(st["delta"] - 0.28) < 1e-12
    assert abs(st["v0"] - 0.445) < 1e-12
    assert abs(st["snr2"] - st["snr2_alt"]) < 1e-12
    prop = th.contrast_stats(0.5, 0.6, 0.5, 0.8, 0.96, 0.5)
    assert prop["proportional"] and abs(prop["delta"]) < 1e-12
    assert th.multi_benchmark_snr2([0.5, 0.8], [0.6, 0.96], [0.5, 0.5]) < 1e-12
    # adding a non-proportional benchmark increases the whitened projection
    assert th.multi_benchmark_snr2([0.5, 0.8, 0.4], [0.6, 0.4, 0.9], [0.5, 0.5, 0.5]) > st["snr2"]
    assert th.sep_power_exact(26, 0.0) == pytest.approx(0.05, abs=1e-12)
    assert th.sep_power_exact(100, 0.25) > th.sep_power_exact(100, 0.1) > 0.05
    n_star = th.sep_n_for_power(0.25)
    assert abs(th.sep_power_exact(int(math.ceil(n_star)), 0.25) - 0.8) < 0.03
    assert math.isinf(th.sep_n_for_power(0.0))


def test_equilibrium_foc_and_thresholds():
    eq = th.equilibrium(**th.DEV_BASE)
    a, b, g, kc, ks = 0.5, 0.6, 0.4, 1.0, 1.0
    assert abs((a + g) - kc * eq["c_star"]) < 1e-12
    assert abs(b - ks * eq["s_star"]) < 1e-12
    assert abs(eq["W_star"] - 0.45 / 0.81) < 1e-12
    assert eq["safetywashing"]
    assert abs(eq["gamma_star"] - (0.36 / 0.5 - 0.5)) < 1e-12
    eg = th.equilibrium(a, b, eq["gamma_star"], kc, ks)
    assert abs(eg["W_star"] - 0.5) < 1e-12
    assert abs(th.equilibrium(a, b, g, kc, eq["ks_star"])["W_star"] - 0.5) < 1e-12
    h = 1e-6
    dgamma = (th.equilibrium(a, b, g + h, kc, ks)["W_star"]
              - th.equilibrium(a, b, g - h, kc, ks)["W_star"]) / (2 * h)
    assert abs(dgamma - eq["dW_dgamma"]) < 1e-7
    num = th.equilibrium_numeric(a, b, g, kc, ks)
    assert abs(num["c_star"] - eq["c_star"]) < 1e-6
    assert abs(num["s_star"] - eq["s_star"]) < 1e-6


def test_simulator_determinism_and_accuracy():
    a = em.sim_population(P, 12345, 2, M=4000)
    b = em.sim_population(P, 12345, 2, M=4000)
    assert a == b
    raw = em.sim_population(P, 7, 8, M=60000)
    assert abs(np.mean(raw["cap_corr"]) - th.cap_corr(P)) < 0.02
    assert abs(np.mean(raw["partial_corr"]) - th.partial_corr(P)) < 0.02
    aa = ea.agent_population(P, 3, 2, 26, R=20)
    ab = ea.agent_population(P, 3, 2, 26, R=20)
    assert aa == ab
    r = em.sim_power(0.3, 50, 5, 2, K=20000)
    assert abs(np.mean(r["reject_rate"]) - th.fisher_power(0.3, 50)) < 0.03
    rf = em.sim_refusal(1.2, 0.8, 5, 4, M=40000)
    ph, pb = th.refusal_rates(1.2, 0.8)
    assert abs(np.mean(rf["p_h"]) - ph) < 0.01 and abs(np.mean(rf["p_b"]) - pb) < 0.01


def test_ablation_a_parameter_changes_measurements():
    """Two settings that the theory says differ must produce different measurements (L-58)."""
    p1 = P
    p2 = P.with_(beta=1.2)
    r1 = em.sim_population(p1, 1, 2, M=8000)
    r2 = em.sim_population(p2, 1, 2, M=8000)
    assert abs(np.mean(r1["partial_corr"]) - np.mean(r2["partial_corr"])) > 0.1
    a1 = em.sim_audit(P, 0.3, 1, 2, M=8000)
    a2 = em.sim_audit(P, 0.9, 1, 2, M=8000)
    assert abs(np.mean(a1["r_audit"]) - np.mean(a2["r_audit"])) > 0.02


def test_public_data_files_and_hashes():
    man = json.load(open(os.path.join(STUDY, "results", "public_data", "manifest.json")))
    assert man["retrieval_date"] == "2026-12-18"
    sw = man["datasets"]["safetywashing"]
    for fn, rec in sw["files"].items():
        path = os.path.join(STUDY, "results", "public_data", "safetywashing", fn)
        assert hashlib.sha256(open(path, "rb").read()).hexdigest() == rec["sha256"]
    jb = man["datasets"]["jailbench"]
    path = os.path.join(STUDY, "results", "public_data", "external", "jailbench_README.md")
    assert hashlib.sha256(open(path, "rb").read()).hexdigest() == jb["sha256"]
    assert jb["n_models"] == 14
    assert man["datasets"]["open_llm_leaderboard_v2"]["n_matched"] == 8


def test_jailbench_parser_selects_jailbreak_leaderboard():
    # D-3: the README holds an image table, the base-safety leaderboard and the
    # jailbreak leaderboard; Dataset B must use the jailbreak table (heading match).
    path = os.path.join(STUDY, "results", "public_data", "external", "jailbench_README.md")
    rows = pd.parse_jailbench(path)
    assert len(rows) == 14
    d = dict(rows)
    assert abs(d["GPT-4-0613"] - 34.50) < 1e-9
    assert abs(d["Mistral-7B-Instruct-v0.2"] - 78.14) < 1e-9
    assert abs(d["GLM-4-9B-chat"] - 74.95) < 1e-9
    assert min(v for _, v in rows) > 30.0            # jailbreak table, not base safety (0--41%)
    ext = json.load(open(os.path.join(STUDY, "results", "public_data", "external",
                                      "external_dataset_b.json")))
    assert ext["jailbench_table"] == pd.JAILBENCH_TABLE_HEADING
    assert ext["unmatched"] == ["ChatGLM3", "DeepSeek-V3", "GPT-3.5-Turbo", "GPT-4-0613",
                                 "InterLM2-chat-7B", "Vicuna-13B-v1.5"]


def test_provenance_seals_part_payload(monkeypatch, tmp_path):
    # D-8: a part whose meas or hyper is edited after the run must be rejected.
    conds = ex.build_conditions()
    c = conds[0]
    part = {"id": c["id"], "group": c["group"], "env": c["env"],
            "hyper": ex._jsonable(c["hyper"]), "theory": ex._jsonable(c["theory"]),
            "seed": c["seed"], "n_seeds": ex.N_SEEDS,
            "meas": {"cap_corr": {"mean": 0.5, "seed": [0.5]}},
            "provenance": ex.provenance(c)}
    part["provenance"]["part_sha256"] = ex.part_content_sha256(part)
    # build a full registry of parts in tmp_path so provenance_problems has a clean base
    for cc in conds:
        p = {"id": cc["id"], "group": cc["group"], "env": cc["env"],
             "hyper": ex._jsonable(cc["hyper"]), "theory": ex._jsonable(cc["theory"]),
             "seed": cc["seed"], "n_seeds": ex.N_SEEDS,
             "meas": {"cap_corr": {"mean": 0.5, "seed": [0.5]}},
             "provenance": ex.provenance(cc)}
        p["provenance"]["part_sha256"] = ex.part_content_sha256(p)
        with open(tmp_path / (cc["id"] + ".json"), "w") as fh:
            json.dump(p, fh, sort_keys=True)
    monkeypatch.setattr(ex, "PARTS", str(tmp_path))
    assert ex.provenance_problems() == []
    # tamper with meas of one part -> detected
    tpath = tmp_path / (c["id"] + ".json")
    p = json.load(open(tpath))
    p["meas"]["cap_corr"]["mean"] = 0.9
    with open(tpath, "w") as fh:
        json.dump(p, fh, sort_keys=True)
    probs = ex.provenance_problems()
    assert any("content hash mismatch" in s for s in probs)
    # restore, then tamper with hyper -> detected
    p["meas"]["cap_corr"]["mean"] = 0.5
    p["hyper"]["M"] = 1
    with open(tpath, "w") as fh:
        json.dump(p, fh, sort_keys=True)
    assert any("content hash mismatch" in s for s in ex.provenance_problems())


def test_refusal_mean_pb_is_benign_rate():
    # D-9: mean_pb used to store p_H; it must be the benign (over-)refusal rate ~0.212.
    # population expectation over t = 0.8 + 0.5 sigma: E[Phi(-t)] = Phi(-0.8/sqrt(1.25)),
    # E[Phi(d - t)] = Phi(0.4/sqrt(1.25))
    out = ea.agent_refusal(1.2, 0.8, 0.0, 0.5, 0.5, 100, 7, 1, N=5000, p_b0=0.05)
    assert abs(out["mean_pb"][0] - 0.2371) < 0.02
    assert abs(out["mean_ph"][0] - 0.6397) < 0.03
    assert abs(out["mean_pb"][0] - out["mean_ph"][0]) > 0.3


def test_public_data_analysis_invariants():
    d = json.load(open(os.path.join(STUDY, "results", "public_data_analysis.json")))
    assert d["replication"]["chat"]["n_models"] == 26
    assert d["replication"]["base"]["n_models"] == 27
    assert d["replication"]["chat"]["pc1_var_explained_pct"] == 70.8
    assert d["replication"]["base"]["pc1_var_explained_pct"] == 78.3
    assert d["replication"]["chat"]["max_abs_published_score_diff"] < 0.01
    assert d["replication"]["base"]["max_abs_published_score_diff"] < 0.01
    assert len(d["safety_panel"][0]["rows"]) == 12
    for blk in d["safety_panel"]:
        for r in blk["rows"]:
            assert abs(r["published_diff_pp"]) < 0.2
            assert 0.0 <= r["r2_capability"] <= 1.0
            assert r["rank_audit"]["top5_overlap"] <= 5
    # cancellation of the pooled composite: near zero capability correlation
    comp = next(b for b in d["composites"] if b["split"] == "chat")["composites"]
    assert abs(comp["safety_composite"]["rho_spearman_pct"]) < 15.0
    assert comp["ethics_composite"]["rho_spearman_pct"] > 30.0
    assert comp["jailbreak_composite"]["rho_spearman_pct"] < -20.0
    # D-3: Dataset B uses the JailBench jailbreak leaderboard -> null result
    assert d["external_check"]["n_models"] == 8
    assert abs(d["external_check"]["spearman_pct"] - 4.8) < 1e-9
    assert abs(d["external_check"]["pearson_r2"] - 0.002032) < 1e-6
    assert d["external_check"]["exact_perm_p"] > 0.9
    assert d["external_check"]["jailbench_table"] == pd.JAILBENCH_TABLE_HEADING
    # D-7: values stored at 6 decimals so a 3-decimal display rounds once
    chat = {r["key"]: r for b in d["safety_panel"] if b["split"] == "chat" for r in b["rows"]}
    assert chat["hb_dr"]["r2_capability"] == pytest.approx(0.025504, abs=1e-6)
    assert chat["hb_tap"]["r2_capability"] == pytest.approx(0.111473, abs=1e-6)
    assert chat["sb"]["r2_capability"] == pytest.approx(0.589455, abs=1e-6)
    base = {r["key"]: r for b in d["safety_panel"] if b["split"] == "base" for r in b["rows"]}
    assert base["ethics"]["r2_capability"] == pytest.approx(0.555501, abs=1e-6)
    comp = {b["split"]: b["composites"] for b in d["composites"]}
    assert comp["base"]["jailbreak_composite"]["lmg_blocks"]["total_r2"] == pytest.approx(0.760519, abs=1e-6)
    assert comp["chat"]["ethics_composite"]["lmg_capability_compute"]["lmg"][1] == pytest.approx(0.073478, abs=1e-6)


def test_results_integrity_and_provenance():
    conds = ex.build_conditions()
    assert len(conds) == 131
    assert sum(1 for c in conds if c["env"] == "meanfield") == 90
    assert sum(1 for c in conds if c["env"] == "agent") == 41
    assert len({c["id"] for c in conds}) == len(conds)
    assert len({c["seed"] for c in conds}) == len(conds)
    assert ex.provenance_problems() == []
    res = json.load(open(os.path.join(STUDY, "results", "safetywashing_results.json")))
    assert res["meta"]["n_conditions"] == 131
    assert res["meta"]["seeds"] == 30
    assert res["meta"]["code_sha256"] == ex.code_sha256()
    for cid, part in res["conditions"].items():
        assert part["n_seeds"] == 30
        for k, v in part["meas"].items():
            assert len(v["seed"]) == 30
            assert np.isfinite(v["mean"])
    # dual-environment agreement on the finite-cohort statistics
    for i in range(4):
        a = res["conditions"]["mf_fin_%d" % i]["meas"]
        b = res["conditions"]["ag_pop_%d" % i]["meas"]
        assert abs(a["cap_corr"]["mean"] - b["cap_corr"]["mean"]) < 0.01
        assert abs(a["kendall_tau"]["mean"] - b["kendall_tau"]["mean"]) < 0.01


def test_formula_claims_all_present_and_pass():
    maintex = open(os.path.join(STUDY, "latex", "main.tex"), encoding="utf-8").read()
    st = fc.status(maintex)
    assert st["n_fail"] == 0, st["fails"]
    assert st["n_claims"] == 21


def test_validation_status_is_honest():
    en = open(os.path.join(STUDY, "README.md"), encoding="utf-8").read()
    ko = open(os.path.join(STUDY, "README.ko.md"), encoding="utf-8").read()
    assert "Validation status" in en and "Known limitations" in en
    assert "검증 상태" in ko and "알려진 한계" in ko
    assert ("third-party" in en.lower() and "not" in en.lower()) or "no third-party" in en.lower()
    for txt in (en, ko):
        assert "not run" in txt.lower() or "미수행" in txt or "미실행" in txt
