"""Unit tests for Study 16 — closed forms, update rules, thresholds and stored results."""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import brentq

STUDY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDY / "src"))

import theory as th              # noqa: E402
import experiments as ex         # noqa: E402
import formula_claims as fc      # noqa: E402
import env_meanfield as emf      # noqa: E402
import env_abm as eab            # noqa: E402

P = th.BASE
RESULTS = STUDY / "results" / "hac_results.json"


def _iterate(m0, c0, c2, n=4000, h=0.0):
    m = float(m0)
    for _ in range(n):
        m = math.tanh(c0 * m + c2 * m * m * m + h)
    return m


# ------------------------------------------------------------------ basic map
def test_tanh_fixed_point_and_residual():
    for c0, c2 in ((0.5, 0.0), (1.1, 0.4), (0.94, 0.72), (1.3, 1.2)):
        for x in th.branches(c0, c2)["roots"]:
            assert abs(math.tanh(c0 * x + c2 * x ** 3) - x) < 1e-12
            assert abs(th.fixed_point_residual(x, c0, c2)) < 1e-12


def test_branches_match_brute_force():
    for c0, c2 in ((0.6, 0.0), (1.02, 0.0), (0.9, 0.72), (0.8, 0.5), (1.1, 0.9)):
        b = th.branches(c0, c2)
        limits = sorted({round(_iterate(m0, c0, c2), 9) for m0 in np.linspace(1e-3, 1, 21)})
        expect = ([0.0] if b["zero_stable"] else []) + ([b["x_hi"]] if b["locked_in"] else [])
        assert len(limits) == len(expect)
        for a, e in zip(sorted(limits), sorted(expect)):
            assert abs(a - e) < 1e-6


def test_positive_roots_against_brentq():
    f = lambda x: math.atanh(x) - 0.94 * x - 0.72 * x ** 3  # noqa: E731
    root = brentq(f, 0.5, 0.999, xtol=1e-15)
    roots = th.positive_roots(0.94, 0.72)
    assert len(roots) == 2
    assert abs(roots[1] - root) < 1e-12


def test_unique_root_near_one_is_found():
    """A root extremely close to 1 (large c2) must still be found by the grid scan."""
    roots = th.positive_roots(1.5, 3.0)
    assert len(roots) == 1 and roots[0] > 0.99
    assert abs(math.tanh(1.5 * roots[0] + 3.0 * roots[0] ** 3) - roots[0]) < 1e-12


def test_pitchfork_scaling_supercritical_and_tricritical():
    for c2 in (0.0, 0.1):
        eps = 1e-4
        x = th.branches(1 + eps, c2)["x_hi"]
        approx = math.sqrt(eps / ((1 + eps) ** 3 / 3 - c2))
        assert abs(x - approx) / approx < 1e-3
    h = 1e-6
    m = _iterate(0.0, 1.0, 0.1, 200000, h=h)
    assert abs(m - (h / (1 / 3 - 0.1)) ** (1 / 3)) / m < 5e-3


def test_susceptibility_matches_response():
    for c0 in (0.3, 0.7, 0.9):
        h = 1e-7
        num = (th.fixed_point_with_field(h, c0, 0.0)
               - th.fixed_point_with_field(-h, c0, 0.0)) / (2 * h)
        assert abs(num - th.susceptibility(c0)) < 1e-4 * th.susceptibility(c0)


def test_stability_edge_of_nonzero_branch():
    for x in (0.3, 0.55, 0.7, 0.85):
        c0, c2 = th.fold_from_x(x)
        assert abs((1 - x * x) * (c0 + 3 * c2 * x * x) - 1.0) < 1e-12


# ------------------------------------------------------------------ fold
def test_fold_identities_and_limits():
    c0s, c2s = th.fold_from_x(1e-3)
    assert abs(c0s - 1.0) < 1e-6 and abs(c2s - 1 / 3) < 1e-6
    for x in (0.2, 0.5, 0.8):
        assert abs(math.atanh(x) - th.fold_from_x(x)[0] * x
                   - th.fold_from_x(x)[1] * x ** 3) < 1e-12


def test_fold_inverses():
    for c2 in (0.4, 0.72, 1.2):
        assert abs(th.fold_from_x(th.fold_x(c2))[0] - th.fold_c0(c2)) < 1e-9
    for c0 in (0.2, 0.8, 0.94):
        assert abs(th.fold_from_x(th.fold_x(th.fold_c2(c0)))[1] - th.fold_c2(c0)) < 1e-9
    assert th.fold_c0(0.30) is None     # no fold below the tricritical value
    assert th.fold_c2(1.05) is None     # the fold curve lives below c0 = 1


def test_lockin_exists_iff_above_fold():
    for c0 in (0.5, 0.8):
        c2 = th.fold_c2(c0)
        f = th.fold_c0(c2)
        assert abs(f - c0) < 1e-9
        assert not th.branches(c0 - 1e-3, c2)["locked_in"]
        assert th.branches(c0 + 1e-3, c2)["locked_in"]


def test_hysteresis_window_width():
    c2 = P.delta * P.nu2
    assert abs(th.hysteresis_width(c2) - (1.0 - th.fold_c0(c2))) < 1e-12
    assert th.hysteresis_width(0.2) == 0.0


# ------------------------------------------------------------------ escape
def test_escape_shock_equals_gap():
    c0, c2 = th.gains(P)
    b = th.branches(c0, c2)
    assert abs(th.escape_shock(c0, c2) - (b["x_hi"] - b["x_lo"])) < 1e-12
    d = th.escape_shock(c0, c2)
    assert th.escape_after_shock(c0, c2, d + 1e-3) is True
    assert th.escape_after_shock(c0, c2, d - 1e-3) is False


def test_tipping_field_is_local_maximum():
    c0, c2 = th.gains(P)
    h = th.tipping_field(c0, c2)
    assert h is not None and h > 0
    disc = (3 * c2 - c0) ** 2 - 12 * c2 * (1 - c0)
    ma = math.sqrt(((3 * c2 - c0) - math.sqrt(disc)) / (6 * c2))
    eps = 1e-6
    hp = (math.atanh(ma + eps) - c0 * (ma + eps) - c2 * (ma + eps) ** 3
          - (math.atanh(ma - eps) - c0 * (ma - eps) - c2 * (ma - eps) ** 3)) / (2 * eps)
    assert abs(hp) < 1e-5
    assert abs((math.atanh(ma) - c0 * ma - c2 * ma ** 3) - h) < 1e-12
    # just below / above the tipping field
    assert _iterate(0.0, c0, c2, 6000, h=h * 0.8) < 0.5
    assert _iterate(0.0, c0, c2, 6000, h=h * 1.2) > 0.5


def test_escape_shock_none_when_not_bistable():
    assert th.escape_shock(1.2, 0.5) is None
    assert th.tipping_field(1.2, 0.5) is None


# ------------------------------------------------------------------ dynamics
def test_step_map_matches_reduction_at_gamma_one():
    """With gamma=1 the 2-D update reproduces the scalar map m' = (1-a)m + a tanh(c0 m + c2 m^3)."""
    Q = P.with_(gamma=1.0)
    for d, e, c, b in ((0, 0, 0, 0), (0.1, 0.05, 0.2, 0.3)):
        c0, c2 = th.gains(Q, d, e, c, b)
        for m in (0.1, 0.4, 0.9):
            a0 = th.fixed_ai(m, Q, b)
            m1, a1 = th.step_map(m, a0, Q, d, e, c, b)
            assert abs(m1 - ((1 - Q.alpha) * m + Q.alpha * math.tanh(c0 * m + c2 * m ** 3))) < 1e-14
            # with gamma = 1 the AI moves first, so a1 is the AI bias implied by the old m
            assert abs(a1 - th.fixed_ai(m, Q, b)) < 1e-14


def test_lag_jacobian_neutral_boundary_independent_of_gamma():
    """The 2-D Jacobian at the origin has an eigenvalue 1 exactly at c0 = 1 for every gamma."""
    for gamma in (0.2, 0.4, 0.7, 1.0):
        for c0 in (0.9, 1.0, 1.1):
            Q = P.with_(gamma=gamma, nu2=0.0)
            alpha = Q.alpha
            bt = Q.beta - Q.eta
            dlt = Q.delta
            nu0 = (c0 - bt) / dlt
            s = 1.0  # tanh'(0)
            J = np.array([[1 - alpha + alpha * s * (bt + dlt * gamma * nu0),
                           alpha * s * dlt * (1 - gamma)],
                          [gamma * nu0, 1 - gamma]])
            eig = np.max(np.abs(np.linalg.eigvals(J)))
            if c0 < 1.0:
                assert eig < 1.0
            elif c0 > 1.0:
                assert eig > 1.0
            else:
                assert abs(eig - 1.0) < 1e-12


def test_pulse_escape_duration_monotone():
    """A stronger pulse of a single lever escapes in no more turns than a weaker one."""
    for lv, hi, lo in (("e", 0.30, 0.20), ("d", 0.25, 0.16), ("b", 0.40, 0.26)):
        th_hi = th.pulse_escape_duration(P, lv, hi)
        th_lo = th.pulse_escape_duration(P, lv, lo)
        assert th_hi <= th_lo


# ------------------------------------------------------------------ intervention thresholds
def test_lockin_threshold_classification():
    for lever in th.LEVERS:
        t = th.lockin_threshold(P, lever)
        assert t is not None and 0.0 < t < 1.0
        assert not th.locked_out(P, **{lever: max(0.0, t - 1e-3)})
        assert th.locked_out(P, **{lever: min(1.0, t + 1e-3)})


def test_lockin_threshold_closed_forms():
    c0, c2 = th.gains(P)
    f = th.fold_c0(c2)
    assert abs(th.lockin_threshold(P, "e") - (c0 - f) / P.chi) < 1e-12
    assert abs(th.lockin_threshold(P, "c") - (c0 - f) / P.beta) < 1e-12
    assert abs(th.lockin_threshold(P, "b") - (1.0 - th.fold_c2(c0) / c2)) < 1e-12
    td = th.lockin_threshold(P, "d")
    c0d, c2d = th.gains(P, d=td)
    assert abs(c0d - th.fold_c0(c2d)) < 1e-7


def test_onset_thresholds_at_high_coupling():
    H = th.HIGH
    for lv in ("d", "e", "c"):
        t = th.onset_threshold(H, lv)
        assert abs(th.gains(H, **{lv: t})[0] - 1.0) < 1e-12
    assert th.onset_threshold(H, "b") is None
    assert th.onset_threshold(P, "e") is None   # baseline already below R_c


def test_echo_block_cannot_remove_lockin_above_pitchfork():
    H = th.HIGH
    assert th.lockin_threshold(H, "b") is None


def test_combined_linear_boundary():
    need = th.combined_needed_reduction(P)
    for e in (0.0, 0.04, 0.08):
        c = th.combined_linear_threshold(P, "e", "c", e)
        c0, c2 = th.gains(P, e=e, c=c)
        assert abs(c0 - th.fold_c0(c2)) < 1e-12
        assert abs(P.chi * e + P.beta * c - need) < 1e-12


def test_mix_boundary_and_monotonicity():
    t = th.mix_boundary(P, {"d": 0.03}, "e")
    assert not th.locked_out(P, d=0.03, e=t - 0.01)
    assert th.locked_out(P, d=0.03, e=t + 0.01)
    # every lever is monotone: increasing it cannot create lock-in
    rng = np.random.default_rng(3)
    for _ in range(60):
        d, e, c, b = rng.uniform(0.0, 0.4, size=4)
        before = th.locked_out(P, d=d, e=e, c=c, b=b)
        for lv, v in (("d", d), ("e", e), ("c", c), ("b", b)):
            kw = {"d": d, "e": e, "c": c, "b": b}
            kw[lv] = min(1.0, v + 0.05)
            assert th.locked_out(P, **kw) or not before


def test_threshold_ordering_quoted_in_text():
    """The manuscript's ordering statement: d* < c* < e* < b*."""
    d = th.lockin_threshold(P, "d")
    c = th.lockin_threshold(P, "c")
    e = th.lockin_threshold(P, "e")
    b = th.lockin_threshold(P, "b")
    assert d < c < e < b


# ------------------------------------------------------------------ KKT
def test_kkt_foc_and_budget():
    for B in (0.05, 0.2, 0.5, 1.0):
        k = th.kkt_mix(B, P)
        assert abs(k["cost"] - B) < 1e-10
        for i, (t, c, m) in enumerate(zip(k["theta"], (P.c_d, P.c_e, P.c_c, P.c_b),
                                          (P.m_d, P.m_e, P.m_c, P.m_b))):
            marg = m * (1 - t) ** (m - 1)
            if 1e-9 < t < 1 - 1e-9:
                assert abs(marg - k["lam"] * c) < 1e-8
            elif t <= 1e-9:
                assert marg <= k["lam"] * c + 1e-9


def test_kkt_corners():
    total = P.c_d + P.c_e + P.c_c + P.c_b
    k0 = th.kkt_mix(0.0, P)
    assert all(abs(x) < 1e-15 for x in k0["theta"]) and k0["status"] == "corner0"
    k1 = th.kkt_mix(total + 1.0, P)
    assert all(abs(x - 1.0) < 1e-15 for x in k1["theta"]) and k1["status"] == "corner1"


def test_kkt_small_budget_active_set():
    k = th.kkt_mix(0.05, P)
    assert k["theta"][0] == 0.0 and k["theta"][3] == 0.0
    assert k["theta"][1] > 0.0 and k["theta"][2] > 0.0


def test_kkt_beats_random_and_equal():
    rng = np.random.default_rng(11)
    B = P.budget
    best = 0.0
    for _ in range(20000):
        t = rng.uniform(0, 1, 4)
        if th.diversity_cost(tuple(t), P) <= B:
            best = max(best, th.diversity(tuple(t), P))
    opt = th.kkt_mix(B, P)["diversity"]
    assert best <= opt + 1e-12
    assert opt >= th.equal_cost_diversity(B, P) - 1e-12
    assert opt >= th.single_lever_diversity(B, 0, P) - 1e-12


def test_kkt_shadow_price():
    h = 1e-5
    d_hi = th.kkt_mix(P.budget + h, P)["diversity"]
    d_lo = th.kkt_mix(P.budget - h, P)["diversity"]
    lam = th.kkt_mix(P.budget, P)["lam"]
    assert abs((d_hi - d_lo) / (2 * h) - lam) < 1e-5


def test_kkt_value_function_concave_increasing():
    curve = th.kkt_pareto_curve(P, 40)
    D = [c["D"] for c in curve]
    assert all(D[i] < D[i + 1] for i in range(len(D) - 1))
    d1 = [D[i + 1] - D[i] for i in range(len(D) - 1)]
    assert all(d1[i] >= d1[i + 1] - 1e-9 for i in range(len(d1) - 1))


def test_diversity_definition_endpoints():
    for theta in ((0, 0, 0, 0), (1, 1, 1, 1)):
        assert th.diversity(tuple(float(x) for x in theta), P) in (0.0, 4.0)
    assert abs(th.diversity((1.0, 0.0, 0.0, 0.0), P) - 1.0) < 1e-12


# ------------------------------------------------------------------ formula claims
def test_formula_claims_snippets_present_and_numeric():
    tex = (STUDY / "latex" / "main.tex").read_text(encoding="utf-8")
    status = fc.status(tex)
    assert status["n_fail"] == 0, status["fails"]
    assert status["n_claims"] >= 18


# ------------------------------------------------------------------ provenance
def _part(cid):
    return json.loads((STUDY / "results" / "parts" / (cid + ".json")).read_text())


def test_part_provenance_clean():
    assert ex.provenance_problems() == []


def test_part_tamper_measurement_detected():
    conds = {c["id"]: c for c in ex.build_conditions()}
    part = _part("a_shock_00")
    part["meas"]["escaped"]["mean"] = 0.99
    probs = ex.part_problems(part, conds["a_shock_00"])
    assert any("content hash" in p for p in probs)


def test_part_tamper_hyper_detected():
    conds = {c["id"]: c for c in ex.build_conditions()}
    part = _part("a_shock_00")
    part["hyper"]["shock"] = 0.99
    probs = ex.part_problems(part, conds["a_shock_00"])
    assert probs


def test_part_tamper_condition_hash_detected():
    conds = {c["id"]: c for c in ex.build_conditions()}
    part = _part("a_shock_00")
    part["provenance"]["condition_sha256"] = "0" * 64
    probs = ex.part_problems(part, conds["a_shock_00"])
    assert probs


def test_macro_names_alpha_only():
    sys.path.insert(0, str(STUDY / "src"))
    import build_tables as bt
    res = json.loads(RESULTS.read_text())
    verif = json.loads((STUDY / "results" / "theory_verification.json").read_text())
    bib = json.loads((STUDY / "results" / "bib_verification.json").read_text())
    M = bt.build_macros(res, verif, bib)
    assert all(name.isalpha() for name, _s, _f in M.claims)
    builtins = {"Pi", "E", "S", "P", "A", "B", "C", "D", "H", "K", "L", "N", "T", "Z"}
    assert not (builtins & {n for n, _s, _f in M.claims})


# ------------------------------------------------------------------ stored results
def test_results_shape():
    res = json.loads(RESULTS.read_text())
    conds = res["conditions"]
    assert res["meta"]["n_conditions"] == len(conds)
    assert res["meta"]["seeds"] == 30
    assert len(conds) >= 100
    envs = {c["env"] for c in conds.values()}
    assert envs == {"meanfield", "abm"}
    for c in conds.values():
        assert c["n_seeds"] == 30 and len(c["provenance"]["code_files"]) == 4
        for v in c["meas"].values():
            if isinstance(v, dict) and "mean" in v:
                assert math.isfinite(v["mean"])


def test_results_classification_consistent():
    """Every stationary condition ends on the branch its closed form predicts."""
    res = json.loads(RESULTS.read_text())
    bad = []
    for cid, c in res["conditions"].items():
        if "m_pred" not in c["theory"] or "m_abs" not in c["meas"]:
            continue
        pred = float(c["theory"]["m_pred"]) > 0.05
        meas = float(c["meas"]["m_abs"]["mean"]) > 0.05
        if pred != meas:
            bad.append((cid, pred, c["meas"]["m_abs"]["mean"]))
    assert bad == []


def test_results_shock_classification():
    res = json.loads(RESULTS.read_text())
    for cid, c in res["conditions"].items():
        if "escaped" not in c["meas"]:
            continue
        meas = c["meas"]["escaped"]["mean"] > 0.5
        assert meas == bool(c["theory"]["escaped"]), cid


def test_results_deviations_quoted_in_text():
    res = json.loads(RESULTS.read_text())
    mx_locked = 0.0
    for c in res["conditions"].values():
        if "m_pred" not in c["theory"] or "m_abs" not in c["meas"]:
            continue
        t = float(c["theory"]["m_pred"])
        if t > 0.05:
            mx_locked = max(mx_locked, abs(float(c["meas"]["m_abs"]["mean"]) - t))
    assert mx_locked < 0.005      # the macro HacDevLocked must be small


def test_figures_newer_than_results():
    """LESSONS L-65: figures regenerated after the last results change."""
    m_res = (STUDY / "results" / "hac_results.json").stat().st_mtime
    for fn in ("fig1_pitchfork.png", "fig2_hysteresis.png", "fig3_thresholds.png",
               "fig4_escape.png", "fig5_kkt.png", "fig6_validation.png"):
        assert (STUDY / "figures" / fn).stat().st_mtime >= m_res, fn


def test_pdf_page_count_in_range():
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open(str(STUDY / "latex" / "main.pdf"))
    n = doc.page_count
    doc.close()
    assert 15 <= n <= 22
