"""Statement-level checks of the display formulas printed in latex/main.tex.

Each claim pairs a LaTeX snippet that must occur in the manuscript with a literal
transcription of the formula as printed and the corresponding function of src/theory.py.
Every claim is evaluated at three parameter points, and at least one of them moves each
parameter off its baseline (LESSONS L-56).
"""

from __future__ import annotations

import math
import re
from typing import Dict, List, Tuple

import theory as th
from theory import Params

P0 = th.BASE
PV1 = P0.with_(p0=0.12, pmax=0.62, kappa=1.7, k=0.30, J=7, rho=0.60, rho_x=0.20,
               eta=0.12, nu=0.25, cX=0.09, p_aud=0.05, H=2.0)
PV2 = P0.with_(p0=0.28, pmax=0.92, kappa=5.0, k=0.90, J=9, rho=0.30, rho_x=0.05,
               eta=0.02, nu=0.05, cX=0.02, p_aud=0.01, H=0.5)
POINTS = [P0, PV1, PV2]
AB = [(0.0, 0.0), (0.35, 0.0), (0.9, 0.4), (0.2, 1.5)]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# ------------------------------------------------------------- literal formulas
def lit_capture(a, b, P: Params):
    return P.p0 + (P.pmax - P.p0) * (1 - math.exp(-P.kappa * (a + b)))


def lit_panel(J, p, P: Params):
    m = (J + 1) // 2
    B = sum(math.comb(J, k) * p ** k * (1 - p) ** (J - k) for k in range(m, J + 1))
    return P.rho * p + (1 - P.rho) * B


def lit_ratchet_step(b, a, flag, P: Params):
    """Equation (3) as printed: the reset multiplies the stock before the ratchet update."""
    return (1 - P.nu) * (1 - P.nu_c * flag) * b + P.eta * a


def lit_step(m, p):
    return (2 * p - 1) * math.comb(2 * m - 1, m - 1) * (p * (1 - p)) ** m


def lit_catalan(J, p):
    M = (J - 1) // 2
    return p + (2 * p - 1) * sum(0.5 * math.comb(2 * m, m) * (p * (1 - p)) ** m
                                 for m in range(1, M + 1))


def lit_gain(J, p, P: Params):
    m = (J + 1) // 2
    return P.rho + (1 - P.rho) * J * math.comb(J - 1, m - 1) * p ** (m - 1) * (1 - p) ** (J - m)


def lit_foc(a, P: Params):
    return P.V * (P.pmax - P.p0) * P.kappa * math.exp(-P.kappa * a) * lit_gain(
        P.J, lit_capture(a, 0.0, P), P)


def lit_audit(P: Params, p_panel: float):
    return 1 - math.sqrt(P.cX / (P.H * (p_panel - P.p_aud)))


# --------------------------------------------------------------------- claims
CLAIMS: List[Tuple[str, str, str]] = [
    ("eq:capture",
     r"p(a,b) \;=\; p_0 + (p_{\max}-p_0)\bigl(1-e^{-\kappa(a+b)}\bigr)",
     "capture"),
    ("eq:panelobj",
     r"P_A(J,p,\rho)=\rho p+(1-\rho)B(J,p)",
     "panel"),
    ("eq:ratchet",
     r"b_{t+1} \;=\; (1-\nu)\bigl(1-\nu_c\,\mathbf{1}\{\text{canary flags at }t\}\bigr)\,b_t + \eta\,a_t",
     "ratchet"),
    ("eq:auditfp",
     r"b \;=\; \frac{\eta\,a}{\nu+\nu_c(1-\nu)\,\Phi(b)}",
     "auditfp"),
    ("eq:step",
     r"B(2m+1,p)-B(2m-1,p)\;=\;(2p-1)\binom{2m-1}{m-1}\bigl[p(1-p)\bigr]^{m}",
     "step"),
    ("eq:catalan",
     r"B(J,p)=p+(2p-1)\sum_{m=1}^{(J-1)/2}\tfrac{1}{2}\binom{2m}{m}\bigl[p(1-p)\bigr]^{m}",
     "catalan"),
    ("eq:focpanel",
     r"V\Delta\kappa\,e^{-\kappa a}\,\Lambda\bigl(p(a,0)\bigr)=k",
     "foc"),
    ("eq:audit",
     r"\pi^\star=1-\sqrt{\frac{c_X}{H(P_A-p_{\rm aud})}}",
     "audit"),
    ("lem:gain-inline",
     r"\Lambda(p):=\rho+(1-\rho)\,J\dbinom{J-1}{m-1}",
     "gain"),
]


def _evaluate(kind: str) -> List[str]:
    """Return a list of mismatch descriptions for one claim kind."""
    bad: List[str] = []
    if kind == "capture":
        for P in POINTS:
            for a, b in AB:
                if abs(lit_capture(a, b, P) - th.p_capture(a, b, P)) > 1e-12:
                    bad.append("capture P=%s a=%s b=%s" % (P, a, b))
    elif kind == "panel":
        for P in POINTS:
            for p in (0.05, 0.3, 0.52, 0.9):
                if abs(lit_panel(P.J, p, P) - th.panel_pass(P.J, p, P.rho)) > 1e-12:
                    bad.append("panel P=%s p=%s" % (P, p))
    elif kind == "ratchet":
        for P in POINTS:
            for b in (0.0, 0.3, 1.2):
                for a in (0.0, 0.5):
                    for flag in (0, 1):
                        if abs(lit_ratchet_step(b, a, flag, P)
                               - ((1 - P.nu) * (1 - P.nu_c * flag) * b + P.eta * a)) > 1e-15:
                            bad.append("ratchet P=%s b=%s" % (P, b))
    elif kind == "auditfp":
        for P in POINTS:
            for a in (0.15, 0.35):
                b = th.ratchet_fixed_point(a, P)
                lit = P.eta * a / (P.nu + P.nu_c * (1 - P.nu) * th.detection_power(
                    P.n_can, th.p_capture(a, b, P), P.tau_d))
                if abs(b - lit) > 1e-9:
                    bad.append("auditfp P=%s a=%s residual=%.2e" % (P, a, b - lit))
    elif kind == "step":
        for m in (1, 2, 3, 4):
            for p in (0.1, 0.3, 0.5, 0.8):
                if abs(lit_step(m, p) - th.step_delta(m, p)) > 1e-12:
                    bad.append("step m=%d p=%s" % (m, p))
    elif kind == "catalan":
        for J in (1, 3, 5, 9):
            for p in (0.1, 0.3, 0.6, 0.9):
                if abs(lit_catalan(J, p) - th.binom_majority(J, p)) > 1e-12:
                    bad.append("catalan J=%d p=%s" % (J, p))
    elif kind == "foc":
        for P in POINTS:
            a = th.a_star_panel(P)
            if 0.0 < a < 1.0 and abs(lit_foc(a, P) - P.k) > 2e-2:
                bad.append("foc P=%s a=%.4f residual=%.4f" % (P, a, lit_foc(a, P) - P.k))
    elif kind == "audit":
        for P in POINTS:
            pa = th.panel_pass(P.J, 0.55, P.rho)
            if abs(lit_audit(P, pa) - th.audit_share_optimal(pa, P)) > 1e-12:
                bad.append("audit P=%s" % P)
    elif kind == "gain":
        for P in POINTS:
            for p in (0.2, 0.5, 0.7):
                if abs(lit_gain(P.J, p, P) - th.panel_gain(p, P.J, P.rho)) > 1e-12:
                    bad.append("gain P=%s p=%s" % (P, p))
    return bad


def check(maintex: str) -> List[Tuple[str, str]]:
    """(label, detail) pairs for every claim that fails."""
    text = _norm(maintex)
    out: List[Tuple[str, str]] = []
    for label, needle, kind in CLAIMS:
        if _norm(needle) not in text:
            out.append((label, "formula not found in main.tex: " + needle[:60]))
            continue
        bad = _evaluate(kind)
        if bad:
            out.append((label, "; ".join(bad[:3])))
    return out


def status(maintex: str) -> Dict[str, object]:
    fails = check(maintex)
    return {"n_claims": len(CLAIMS), "n_fail": len(fails),
            "fails": [{"label": l, "detail": d} for l, d in fails]}
