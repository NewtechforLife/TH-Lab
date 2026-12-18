"""Unit tests for Study 11: closed forms, boundary cases, dynamics and both environments."""

from __future__ import annotations

import json
import math
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import theory as th          # noqa: E402
import env_vigilance as ev   # noqa: E402
import env_stream as es      # noqa: E402
import experiments as ex     # noqa: E402

P = th.BASE
F0 = P.f
PREC0 = th.precision(F0, P)
Q0 = th.roc_q(F0, P)
LAM0 = th.alert_rate(F0, P)
LC0 = th.lam_crit(PREC0, P)


# ------------------------------------------------------------------ ROC / screen
def test_roc_boundaries_and_monotonicity():
    assert abs(th.roc_q(1.0, P) - 1.0) < 1e-15
    assert th.roc_q(0.1, P) > 0.1  # useful screen: q > f for 0 < alpha < 1
    assert abs(th.alert_rate(1.0, P) - P.nu) < 1e-12
    assert th.alert_rate(0.05, P) < th.alert_rate(0.2, P) < th.alert_rate(0.6, P)
    assert th.precision(0.05, P) > th.precision(0.2, P) > th.precision(0.6, P)
    assert abs(th.precision(1.0, P) - P.pi) < 1e-12
    assert th.precision(1e-12, P) > 0.9999
    assert abs(th.missed_rate(F0, P) - P.nu * P.pi * (1 - Q0)) < 1e-12


def test_q_from_lp_is_inverse_of_alert_rate():
    q = th.q_from_lp(LAM0, PREC0, P)
    assert abs(q - Q0) < 1e-12


# ------------------------------------------------------------------ cost / verification
def test_cost_formula_matches_outcome_enumeration():
    x, lam, prec = 0.6, 30.0, 0.15
    q = th.q_from_lp(lam, prec, P)
    f = (1 - prec) * lam / (P.nu * (1 - P.pi))
    v = x / (x + lam * P.T)
    r_ha, r_hc = P.nu * P.pi * q, P.nu * P.pi * (1 - q)
    r_ba = P.nu * (1 - P.pi) * f
    brute = (r_hc * P.D
             + r_ha * (x * (P.c + (1 - v) * P.D))
             + r_ba * (x * (P.c + (1 - v) * P.F) + (1 - x) * P.F))
    assert abs(brute - th.cost_rate(x, lam, prec, P, q=q)) < 1e-10


def test_verify_rule_equivalence():
    lam, prec = 20.0, 0.18
    for x in (0.05, 0.5, 0.95):
        lhs = (th.cost_rate(1.0, lam, prec, P) - th.cost_rate(0.0, lam, prec, P))
        assert isinstance(lhs, float)
    # verify iff v S > c + pD  <=>  dC/dx at fixed v is negative
    x = 0.99
    v = th.v_quality(x, lam, P)
    h = 1e-6
    dC = (th.cost_rate(x + h, lam, prec, P) - th.cost_rate(x - h, lam, prec, P)) / (2 * h)
    assert (dC < 0) == (v * th.stakes(prec, P) > P.c + prec * P.D)


def test_never_verify_when_false_alarm_stake_below_cost():
    p_hi = 1.0 - P.c / P.F + 0.01
    lam = 15.0
    xs = np.linspace(0, 1, 51)
    vals = [th.cost_rate(x, lam, p_hi, P) for x in xs]
    assert min(vals) == pytest.approx(vals[0], abs=1e-9)
    assert th.lam_crit(p_hi, P) < 0
    assert all(th.delta_verify(x, lam, p_hi, P) < 0 for x in xs)


def test_second_derivative_closed_form():
    for x in (0.1, 0.4, 0.9):
        h = 1e-4
        f = lambda z: th.cost_rate(z, 25.0, 0.18, P)
        num = (f(x + h) - 2 * f(x) + f(x - h)) / h ** 2
        cl = th.second_derivative_cost(x, 25.0, 0.18, P)
        assert cl < 0
        assert num == pytest.approx(cl, rel=1e-4)


def test_critical_rate_is_the_corner_switch():
    fn = lambda lam: th.cost_rate(1.0, lam, PREC0, P) - th.cost_rate(0.0, lam, PREC0, P)
    assert fn(LC0 * 0.99) < 0
    assert fn(LC0 * 1.01) > 0
    assert abs(LC0 - ((1 - PREC0) * P.F - P.c) / ((P.c + PREC0 * P.D) * P.T)) < 1e-12


def test_tipping_point_is_zero_of_delta_and_stable_basins():
    lam = 0.6 * LC0
    xt = th.x_tipping(lam, PREC0, P)
    assert abs(th.delta_verify(xt, lam, PREC0, P)) < 1e-12
    assert th.delta_verify(xt - 0.02, lam, PREC0, P) < 0 < th.delta_verify(xt + 0.02, lam, PREC0, P)
    assert abs(xt - lam / LC0) < 1e-12
    assert th.x_tipping(LC0, PREC0, P) == pytest.approx(1.0)


def test_gate_value_peak_and_concavity():
    ls = th.lam_star(PREC0, P)
    assert 0 < ls < LC0
    assert th.gate_value(ls, PREC0, P) > th.gate_value(ls * 0.9, PREC0, P)
    assert th.gate_value(ls, PREC0, P) > th.gate_value(ls * 1.1, PREC0, P)
    C0 = P.c + PREC0 * P.D
    u = math.sqrt(th.stakes(PREC0, P) / C0) - 1
    assert th.gate_value(ls, PREC0, P) == pytest.approx(C0 * u * u / P.T, rel=1e-12)
    assert th.gate_value(0.0, PREC0, P) == 0.0 and th.gate_value(LC0, PREC0, P) == 0.0


def test_accuracy_and_safety_boundaries():
    # x=0: safety = q, accuracy = pi q + (1-pi)(1-f)
    q, lam, prec = Q0, LAM0, PREC0
    f = 1 - (prec * (1 - P.pi)) / ((1 - prec) * P.pi) * 0  # placeholder, computed below
    f = (1 - prec) * lam / (P.nu * (1 - P.pi))
    assert th.safety(0.0, lam, prec, P, q=q) == pytest.approx(q, rel=1e-12)
    assert th.accuracy(0.0, lam, prec, P, q=q) == pytest.approx(
        P.pi * q + (1 - P.pi) * (1 - f), rel=1e-12)
    # x=1: safety = q v(1)
    v1 = th.v_quality(1.0, lam, P)
    assert th.safety(1.0, lam, prec, P, q=q) == pytest.approx(q * v1, rel=1e-12)


def test_bias_linearity_and_lock():
    bm = th.b_max(PREC0, P)
    assert bm == pytest.approx(((1 - PREC0) * P.F - P.c) / th.stakes(PREC0, P), rel=1e-12)
    for b in (0.0, 0.2, 0.4):
        assert th.lam_crit_bias(PREC0, P, b) == pytest.approx(LC0 * (1 - b / bm), rel=1e-12)
    assert th.lam_crit_bias(PREC0, P, bm) == pytest.approx(0.0, abs=1e-12)
    assert th.bias_star(1.0, PREC0, P) == 0.0
    assert th.bias_star(0.0, PREC0, P) == 1.0
    x = 0.4
    bs = th.bias_star(x, PREC0, P)
    assert abs(th.bias_rate(x, bs, PREC0, P)) < 1e-12
    assert th.bias_rate(x, bs - 0.05, PREC0, P) > 0 > th.bias_rate(x, bs + 0.05, PREC0, P)


def test_fatigue_sustained_rate_and_cooldown():
    ls = th.lam_sustain(PREC0, P)
    assert ls < LC0
    assert th.attention_ceiling(ls, P) == pytest.approx(th.x_tipping(ls, PREC0, P), rel=1e-12)
    lam = 0.5 * (ls + LC0)
    r = th.cooldown_rest(lam, PREC0, P)
    assert 0 < r < 1
    assert th.attention_ceiling(lam * (1 - r), P) == pytest.approx(th.x_tipping(lam, PREC0, P), rel=1e-12)
    assert th.rotation_staff(1.5 * ls, PREC0, P) == pytest.approx(1.5, rel=1e-12)


def test_selective_escalation_boundary_and_optimum():
    lam, prec = 161.457, 0.058575
    sig, p_low = 0.4, 0.017
    p_high = th.prec_after_tier(prec, sig, p_low)
    assert abs(sig * p_low + (1 - sig) * p_high - prec) < 1e-12
    lc_low = th.lam_crit(p_low, P)
    assert sig * lam < lc_low   # escalated stream stays engaged
    # collapsed selective escalation equals collapsed escalate-all
    assert th.escalation_cost_rate(0.0, lam, prec, sig, p_low, P) == pytest.approx(
        th.cost_rate(0.0, lam, prec, P), rel=1e-10)
    # opt share: derivative zero at closed form (tier precisions fixed)
    lam_s, p_low2, p_high2 = 100.0, 0.05, 0.30
    sg = th.escalation_share_opt(lam_s, p_low2, p_high2, P)
    def J(s):
        s_low = th.stakes(p_low2, P)
        lam_e = s * lam_s
        v = 1.0 / (1.0 + lam_e * P.T)
        return (lam_s * (1 - s) * (1 - p_high2) * P.F + lam_e * (P.c + (1 - v) * s_low))
    h = 1e-6
    assert abs((J(sg + h) - J(sg - h)) / (2 * h)) < 1e-5


def test_budget_cap_optimum_and_gain():
    ls = th.lam_star(PREC0, P)
    lam = 5 * ls
    h = 1e-4
    f = lambda L: th.cap_cost_rate(lam, PREC0, P, L)
    assert (f(ls + h) - 2 * f(ls) + f(ls - h)) / h ** 2 > 0
    assert abs((f(ls + h) - f(ls - h)) / (2 * h)) < 1e-4
    assert th.cap_gain(lam, PREC0, P) == pytest.approx(th.cap_gain_closed(PREC0, P), rel=1e-9)
    assert th.cap_cost_rate(lam, PREC0, P, th.lam_star(PREC0, P)) < th.cost_rate(0.0, lam, PREC0, P)
    assert th.cap_cost_rate(lam, PREC0, P, lam) == pytest.approx(th.cost_rate(1.0, lam, PREC0, P))


def test_blind_audit_threshold_monotone_and_restart():
    lcs = [th.lam_crit_audit(PREC0, P, a) for a in (0.0, 0.1, 0.2, 0.4)]
    assert all(b < a for a, b in zip(lcs, lcs[1:]))
    assert lcs[0] == pytest.approx(LC0, rel=1e-12)
    lam = 0.7 * LC0
    xt = th.audit_restart_threshold(lam, PREC0, P)
    assert th.stakes(PREC0, P) * th.v_quality(xt, lam, P) == pytest.approx(
        P.c + PREC0 * P.D, rel=1e-12)
    assert th.audit_optimal(10.0, PREC0, P) == 1.0
    assert th.audit_optimal(1000.0, PREC0, P) == 0.0


def test_parameter_changes_move_the_thresholds():
    # every parameter must bite (LESSSONS L-58/59 guard)
    base = LC0
    for kw in ({"D": 900.0}, {"F": 150.0}, {"c": 5.0}, {"T": 0.01}, {"alpha": 0.4}):
        Pv = P.with_(**kw)
        lc = th.lam_crit(th.precision(Pv.f, Pv), Pv)
        if "alpha" in kw:
            lam = th.alert_rate(Pv.f, Pv)
            assert abs(lam - LAM0) > 1e-6
        else:
            assert abs(lc - base) > 1e-6


# ------------------------------------------------------------------ environments
def test_vigilance_fold_and_basin():
    hi = ev.simulate({"lam": 0.5 * LC0, "prec": PREC0, "x0": 0.95, "horizon": 6.0, "noise": 0.0},
                     n_seeds=2, seed=1)
    lo = ev.simulate({"lam": 1.3 * LC0, "prec": PREC0, "x0": 0.95, "horizon": 6.0, "noise": 0.0},
                     n_seeds=2, seed=1)
    assert min(hi["x_end"]) > 0.9
    assert max(lo["x_end"]) < 0.05
    xt = th.x_tipping(0.5 * LC0, PREC0, P)
    above = ev.simulate({"lam": 0.5 * LC0, "prec": PREC0, "x0": xt + 0.05, "horizon": 8.0,
                         "noise": 0.002}, n_seeds=3, seed=2)
    below = ev.simulate({"lam": 0.5 * LC0, "prec": PREC0, "x0": xt - 0.05, "horizon": 8.0,
                         "noise": 0.002}, n_seeds=3, seed=2)
    assert min(above["x_end"]) > 0.8
    assert max(below["x_end"]) < 0.2


def test_vigilance_is_deterministic_given_seed():
    h = {"lam": 0.7 * LC0, "prec": PREC0, "x0": 0.9, "horizon": 3.0}
    a = ev.simulate(h, n_seeds=3, seed=99)
    b = ev.simulate(h, n_seeds=3, seed=99)
    assert a == b


def test_vigilance_bias_and_fatigue_bite():
    h0 = {"lam": 0.7 * LC0, "prec": PREC0, "x0": 0.95, "b": 0.0, "horizon": 8.0, "noise": 0.0}
    hb = dict(h0, b=0.45)
    assert ev.simulate(h0, 1, 3)["x_end"][0] > 0.9
    assert ev.simulate(hb, 1, 3)["x_end"][0] < 0.1     # large bias collapses the engaged state
    lam = 0.7 * LC0
    hf = {"lam": lam, "prec": PREC0, "x0": 0.95, "fatigue": True, "horizon": 12.0,
          "noise": 0.0}
    r_fat = ev.simulate(hf, 1, 4)["x_end"][0]
    assert r_fat == pytest.approx(th.attention_ceiling(lam, P), abs=0.02)
    # fatigue bites between lambda_sus and lambda_c: the ceiling falls below the
    # tipping point and the state collapses; a cooldown restores it
    lam2 = 0.97 * LC0
    assert th.lam_sustain(PREC0, P) < lam2 < LC0
    hf2 = {"lam": lam2, "prec": PREC0, "x0": 0.99, "fatigue": True, "horizon": 30.0,
           "noise": 0.0}
    assert ev.simulate(hf2, 1, 4)["x_end"][0] < 0.05
    hc = dict(hf2, cooldown_r=0.9)
    assert ev.simulate(hc, 1, 4)["x_end"][0] > 0.5


def test_stream_roc_realisation_and_accounting():
    h = {"policy": "all", "f": 0.2, "horizon": 10.0, "eta": 0.5, "noise": 0.0}
    raw = es.simulate(h, n_seeds=8, seed=7)
    lam = th.alert_rate(0.2, P)
    assert abs(np.mean(raw["alerts"]) / 10.0 - lam) / lam < 0.05
    # accuracy formula matches the realised decisions
    prec = th.precision(0.2, P)
    q = th.roc_q(0.2, P)
    x = float(np.mean(raw["x_late"]))
    assert x > 0.9
    acc_th = th.accuracy(x, lam, prec, P, q=q)
    assert abs(float(np.mean(raw["accuracy_late"])) - acc_th) < 0.01
    saf_th = th.safety(x, lam, prec, P, q=q)
    assert abs(float(np.mean(raw["safety_late"])) - saf_th) < 0.02


def test_stream_policies_and_determinism():
    h = {"policy": "all", "f": 0.15, "horizon": 4.0, "eta": 0.5}
    assert es.simulate(h, 2, 5) == es.simulate(h, 2, 5)
    # audit with a=0 and no audit cost equals the plain policy
    h0 = {"policy": "audit", "f": 0.15, "audit": 0.0, "horizon": 4.0, "eta": 0.5}
    ra = es.simulate(h0, 2, 5)
    assert abs(np.mean(ra["cost_rate"]) - np.mean(es.simulate(h, 2, 5)["cost_rate"])) < 1e-6
    # cap at budget >= lambda equals the uncapped policy
    hc = {"policy": "cap", "f": 0.15, "budget": 1e6, "horizon": 4.0, "eta": 0.5}
    assert abs(np.mean(es.simulate(hc, 2, 5)["cost_rate"])
               - np.mean(es.simulate(h, 2, 5)["cost_rate"])) < 1e-6
    # rotation k=1 equals the plain policy
    hr = {"policy": "rot", "f": 0.15, "k": 1, "horizon": 4.0, "eta": 0.5}
    assert abs(np.mean(es.simulate(hr, 2, 5)["cost_rate"])
               - np.mean(es.simulate(h, 2, 5)["cost_rate"])) < 1e-6
    # audit lowers the cost in the collapsed state
    ha = {"policy": "audit", "f": 0.8, "audit": 0.4, "horizon": 8.0, "eta": 0.5}
    hb = {"policy": "audit", "f": 0.8, "audit": 0.0, "horizon": 8.0, "eta": 0.5}
    assert np.mean(es.simulate(ha, 4, 6)["cost_rate"]) < np.mean(es.simulate(hb, 4, 6)["cost_rate"])


def test_stream_selective_escalation_tier_arithmetic():
    f, u = 0.8, 0.5
    lam_e, p_l = es._prec_tier(f, u, P)
    q_hi, q_lo = f ** P.alpha, u ** P.alpha
    haz = P.pi * (q_hi - q_lo)
    ben = (1 - P.pi) * (f - u)
    assert lam_e == pytest.approx(P.nu * (haz + ben))
    assert p_l == pytest.approx(haz / (haz + ben))
    # the escalated stream is the least confident part of the alert stream
    assert p_l < th.precision(f, P)


def test_roc_has_two_crossings_and_the_window_between_them():
    roots = th.roc_crossings_f(P)
    assert len(roots) == 2
    lo, hi = roots
    assert lo == pytest.approx(0.0075547, rel=1e-4)
    assert hi == pytest.approx(0.4667962, rel=1e-5)
    for rt in roots:
        assert abs(th.roc_gap(rt, P)) < 1e-9
    # outside the window the stream is collapsed, inside it is engaged
    assert th.roc_gap(0.001, P) > 0 and th.roc_gap(0.8, P) > 0
    for f in np.linspace(0.05, 0.45, 9):
        assert th.roc_gap(f, P) < 0
    assert th.roc_crossing_f(P) == pytest.approx(hi)   # the collapse boundary is the upper root


def test_cap_gain_equality_needs_lambda_above_the_cap_optimum():
    ls = th.lam_star(PREC0, P)
    # below Lambda* the optimum budget is the whole stream: the cap is C(1) and the gain is V(lam)
    lam_low = 5.0
    assert lam_low < ls
    assert th.cap_gain(lam_low, PREC0, P) == 0.0
    assert th.cap_cost_rate(lam_low, PREC0, P, lam_low) == pytest.approx(
        th.cost_rate(1.0, lam_low, PREC0, P), rel=1e-12)
    assert th.cost_rate(0.0, lam_low, PREC0, P) - th.cap_cost_rate(lam_low, PREC0, P, lam_low) \
        == pytest.approx(th.gate_value(lam_low, PREC0, P), rel=1e-12)
    # above Lambda* the closed form of Proposition 7(iii) holds
    lam_high = 25.0
    assert lam_high > ls
    assert th.cap_gain(lam_high, PREC0, P) == pytest.approx(th.cap_gain_closed(PREC0, P), rel=1e-9)


def test_audit_window_closes_at_a_max():
    a_max = 1.0 - P.c / ((1.0 - PREC0) * P.F)
    assert th.lam_crit_audit(PREC0, P, a_max) == pytest.approx(0.0, abs=1e-9)
    assert th.lam_crit_audit(PREC0, P, 0.9 * a_max) < LC0
    assert th.lam_crit_audit(PREC0, P, min(a_max + 0.01, 0.99)) < 0


def test_fatigue_rate_partials_have_the_stated_signs():
    for prec in (PREC0, 0.25):
        h = 1e-5
        da = (th.lam_sustain(prec, P.with_(alpha_f=P.alpha_f + h))
              - th.lam_sustain(prec, P.with_(alpha_f=P.alpha_f - h))) / (2 * h)
        dr = (th.lam_sustain(prec, P.with_(rho_f=P.rho_f + h))
              - th.lam_sustain(prec, P.with_(rho_f=P.rho_f - h))) / (2 * h)
        assert da < 0 < dr


def test_every_vigilance_condition_stays_roc_realizable():
    """A condition's own (lambda, p) pair must satisfy q = lambda p/(nu pi) <= 1 (LESSSONS L-75)."""
    for c in ex.build_conditions():
        if c["env"] != "vigilance":
            continue
        lam = c["hyper"].get("lam", c["hyper"].get("lam_peak"))
        q = lam * c["hyper"]["prec"] / (P.nu * P.pi)
        assert q <= 1.0 + 1e-9, (c["id"], lam, q)


# ------------------------------------------------------------------ result integrity
def test_condition_registry_and_parts():
    conds = ex.build_conditions()
    ids = [c["id"] for c in conds]
    assert len(ids) == len(set(ids))
    assert len(conds) >= 100
    seeds = [c["seed"] for c in conds]
    assert len(seeds) == len(set(seeds))
    assert all(c["env"] in ("vigilance", "stream") for c in conds)
    parts = os.path.join(ROOT, "results", "parts")
    if os.path.isdir(parts):
        have = {f[:-5] for f in os.listdir(parts) if f.endswith(".json")}
        assert set(ids) <= have
    merged = os.path.join(ROOT, "results", "hitl_results.json")
    if os.path.exists(merged):
        res = json.load(open(merged))
        assert res["meta"]["n_conditions"] == len(conds)
        assert res["meta"]["seeds"] == 30
        for c in conds:
            assert c["id"] in res["conditions"]


def test_merged_results_agree_with_theory():
    merged = os.path.join(ROOT, "results", "hitl_results.json")
    if not os.path.exists(merged):
        pytest.skip("merged results not built yet")
    res = json.load(open(merged))
    worst = 0.0
    for cid, c in res["conditions"].items():
        t, m = c["theory"], c["meas"]
        xp = t.get("x_pred", t.get("x_star"))
        if xp is not None and "x_end" in m and c["env"] == "vigilance":
            worst = max(worst, abs(m["x_end"]["mean"] - xp))
        if xp is not None and "x_late" in m:
            worst = max(worst, abs(m["x_late"]["mean"] - xp))
    assert worst < 0.06


def test_summary_documents_quote_current_numbers():
    """README, README.ko and the Korean summary quote the same numbers as the macros
    (LESSONS L-57 guard against summary drift)."""
    mac_path = os.path.join(ROOT, "latex", "macros.tex")
    if not os.path.exists(mac_path):
        pytest.skip("macros.tex not built yet")
    import re
    tex = open(mac_path).read()
    mac = {m.group(1): m.group(2) for m in re.finditer(r"\\newcommand\{\\([A-Za-z]+)\}\{([^{}]*)\}", tex)}
    names = ["HfLcZero", "HfLamStar", "HfGateStar", "HfLamSus", "HfCoolR", "HfXtipZero",
             "HfBmax", "HfCostColEight", "HfSelCost", "HfCostCapEight", "HfCostRotFour",
             "HfCostAuditHalf", "HfLamStarEight", "HfNumTests", "HfNumCited", "HfFcrossLow",
             "HfCostColStar", "HfCostAuditOne"]
    for doc in ("README.md", "README.ko.md", "manuscript_kr.md"):
        text = open(os.path.join(ROOT, doc)).read()
        for nm in names:
            assert mac[nm] in text, (doc, nm, mac[nm])
