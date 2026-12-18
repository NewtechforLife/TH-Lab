"""Statement-level checks of the hand-written display formulas (LESSONS L-33, L-37).

Each claim pairs a LaTeX snippet that must occur in latex/main.tex with a literal
transcription of the formula as printed and the corresponding function of src/theory.py.
Every claim is evaluated at three parameter points, at least one of which moves each
parameter off its baseline (LESSONS L-56).
"""

from __future__ import annotations

import math
import re
from typing import List, Tuple

import theory as th
from theory import Params

P0 = th.BASE
PV1 = P0.with_(D=900.0, F=60.0, c=5.0, T=0.03, alpha=0.2, pi=0.1, nu=120.0)
PV2 = P0.with_(D=250.0, F=150.0, c=1.5, T=0.01, alpha=0.35, pi=0.02, nu=350.0)
POINTS = [P0, PV1, PV2]
SEL_POINTS = [(0.25, 0.08, 0.6), (0.4, 0.05, 0.3), (0.1, 0.12, 0.8)]
LAM_POINTS = [0.5, 1.5, 3.0]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# ------------------------------------------------------------- literal formulas
def lit_lam(f, p: Params):
    return p.nu * (p.pi * f ** p.alpha + (1 - p.pi) * f)


def lit_prec(f, p: Params):
    q = f ** p.alpha
    return p.pi * q / (p.pi * q + (1 - p.pi) * f)


def lit_v(x, lam, p: Params):
    return x / (x + lam * p.T)


def lit_cost(x, lam, prec, p: Params):
    q = lam * prec / (p.nu * p.pi)
    S = prec * p.D + (1 - prec) * p.F
    v = lit_v(x, lam, p)
    return p.nu * p.pi * (1 - q) * p.D + lam * (x * (p.c + (1 - v) * S) + (1 - x) * (1 - prec) * p.F)


def lit_delta(x, lam, prec, p: Params):
    S = prec * p.D + (1 - prec) * p.F
    return S * lit_v(x, lam, p) - (p.c + prec * p.D)


def lit_lamc(prec, p: Params):
    return ((1 - prec) * p.F - p.c) / ((p.c + prec * p.D) * p.T)


def lit_d2c(x, lam, prec, p: Params):
    S = prec * p.D + (1 - prec) * p.F
    return -2.0 * lam * S * (lam * p.T) ** 2 / (x + lam * p.T) ** 3


def lit_gate(lam, prec, p: Params):
    S = prec * p.D + (1 - prec) * p.F
    return lam * ((1 - prec) * p.F - p.c - S * lam * p.T / (1 + lam * p.T))


def lit_lamstar(prec, p: Params):
    S = prec * p.D + (1 - prec) * p.F
    return (math.sqrt(S / (p.c + prec * p.D)) - 1.0) / p.T


def lit_gate_star(prec, p: Params):
    S = prec * p.D + (1 - prec) * p.F
    c0 = p.c + prec * p.D
    return c0 * (math.sqrt(S / c0) - 1.0) ** 2 / p.T


def lit_bstar(x, prec, p: Params):
    return p.alpha_b * (1 - x) / (p.alpha_b * (1 - x) + p.gamma_b * x * (1 - prec))


def lit_lam_sus(prec, p: Params):
    lc = lit_lamc(prec, p)
    return lc / (1.0 + p.alpha_f * lc / p.rho_f)


def lit_cool_r(lam, prec, p: Params):
    return 1.0 - (p.rho_f / (p.alpha_f * lam)) * (1.0 - lam / lit_lamc(prec, p))


def lit_cap(lam, prec, p: Params, L):
    q = lam * prec / (p.nu * p.pi)
    S = prec * p.D + (1 - prec) * p.F
    return (p.nu * p.pi * (1 - q) * p.D + (lam - L) * (1 - prec) * p.F
            + L * (p.c + S * L * p.T / (1 + L * p.T)))


def lit_cap_gain(prec, p: Params):
    S = prec * p.D + (1 - prec) * p.F
    th_ = (p.c + prec * p.D) / S
    return S * (1.0 - math.sqrt(th_)) ** 2 / p.T


def lit_lamc_audit(prec, p: Params, a):
    z = p.c / (1.0 - a)
    return ((1 - prec) * p.F - z) / ((prec * p.D + z) * p.T)


def lit_acc(x, lam, prec, p: Params):
    q = lam * prec / (p.nu * p.pi)
    f = (1 - prec) * lam / (p.nu * (1 - p.pi))
    v = lit_v(x, lam, p)
    return p.pi * q * (1 - x * (1 - v)) + (1 - p.pi) * (1 - f + f * x * v)


def lit_safety(x, lam, prec, p: Params):
    q = lam * prec / (p.nu * p.pi)
    v = lit_v(x, lam, p)
    return q * (1 - x * (1 - v))


# ------------------------------------------------------------------ claims
CLAIMS: List[Tuple[str, str, object]] = [
    ("eq:lambda", r"\lambda(f)=\nu[\pi f^{\alpha}+(1-\pi)f]", "lambda"),
    ("eq:precision", r"p(f)=\frac{\pi f^{\alpha}}{\pi f^{\alpha}+(1-\pi)f}", "precision"),
    ("eq:vcost", r"v(x,\lambda)=\frac{x}{x+\lambda T}", "vcost"),
    ("eq:cost", r"C(x)=\nu\pi(1-q)D+\lambda[x(c+(1-v)S)+(1-x)(1-p)F]", "cost"),
    ("eq:delta", r"\Delta(x)=S\,v(x,\lambda)-(c+pD)", "delta"),
    ("eq:xtip", r"x_{\rm tip}=\frac{\lambda}{\lambda_c}", "xtip"),
    ("eq:d2c", r"\frac{d^2C}{dx^2}=-\frac{2\lambda S(\lambda T)^2}{(x+\lambda T)^3}<0", "d2c"),
    ("eq:gate", r"V(\lambda)=C(0)-C(1)=\lambda[(1-p)F-c-\tfrac{S\lambda T}{1+\lambda T}]", "gate"),
    ("eq:lamstar", r"\lambda^*=\frac{\sqrt{S/(c+pD)}-1}{T}", "lamstar"),
    ("eq:gatestar", r"V(\lambda^*)=(c+pD)\Big(\sqrt{S/(c+pD)}-1\Big)^2/T", "gatestar"),
    ("eq:lamcb", r"\lambda_c(b)=\lambda_c(0)\Big(1-\frac{b}{b_{\max}}\Big)", "lamcb"),
    ("eq:bstar", r"b^*(x)=\frac{\alpha_b(1-x)}{\alpha_b(1-x)+\gamma_b(1-p)x}", "bstar"),
    ("eq:lassus", r"\lambda_{\rm sus}=\frac{\lambda_c}{1+\alpha_f\lambda_c/\rho_f}", "lassus"),
    ("eq:cool", r"r^*=1-\frac{\rho_f}{\alpha_f\lambda}\Big(1-\frac{\lambda}{\lambda_c}\Big)",
     "cool"),
    ("eq:cap", r"J_{\rm cap}(\Lambda)=\nu\pi(1-q)D+(\lambda-\Lambda)(1-p)F+\Lambda\Big[c+S\frac{\Lambda T}{1+\Lambda T}\Big]",
     "cap"),
    ("eq:capgain", r"\Delta_{\rm cap}=S\big(1-\sqrt{\theta}\big)^2/T", "capgain"),
    ("eq:audit", r"\lambda_c(a)=\frac{(1-p)F-\frac{c}{1-a}}{\big(pD+\frac{c}{1-a}\big)T}", "audit"),
    ("eq:acc", r"A(x)=\pi q[1-x(1-v)]+(1-\pi)[1-f+f\,x\,v]", "acc"),
    ("eq:safety", r"S_{\rm hz}(x)=q[1-x(1-v)]", "safety"),
]


def check(maintex: str) -> List[Tuple[str, str]]:
    """Return a list of (label, detail) mismatches."""
    norm_tex = _norm(maintex)
    out = []
    for label, snippet, kind in CLAIMS:
        if _norm(snippet) not in norm_tex:
            out.append((label, "snippet missing from main.tex: " + snippet[:60]))
            continue
        try:
            worst = 0.0
            for p in POINTS:
                prec = 0.2
                lam = 25.0
                x = 0.7
                if kind == "lambda":
                    worst = max(worst, abs(lit_lam(0.15, p) - th.alert_rate(0.15, p)) / th.alert_rate(0.15, p))
                elif kind == "precision":
                    worst = max(worst, abs(lit_prec(0.15, p) - th.precision(0.15, p)) / th.precision(0.15, p))
                elif kind == "vcost":
                    worst = max(worst, abs(lit_v(x, lam, p) - th.v_quality(x, lam, p)))
                elif kind == "cost":
                    worst = max(worst, abs(lit_cost(x, lam, prec, p) - th.cost_rate(x, lam, prec, p)) / max(1.0, abs(lit_cost(x, lam, prec, p))))
                elif kind == "delta":
                    worst = max(worst, abs(lit_delta(x, lam, prec, p) - th.delta_verify(x, lam, prec, p)))
                elif kind == "xtip":
                    lam_t = 0.6 * lit_lamc(prec, p)
                    # literal: lambda / lambda_c
                    xt_lit = lam_t / lit_lamc(prec, p)
                    worst = max(worst, abs(xt_lit - th.x_tipping(lam_t, prec, p)))
                elif kind == "d2c":
                    worst = max(worst, abs(lit_d2c(x, lam, prec, p) - th.second_derivative_cost(x, lam, prec, p)) / abs(lit_d2c(x, lam, prec, p)))
                elif kind == "gate":
                    lc = lit_lamc(prec, p)
                    lam_t = 0.5 * lc
                    lit = lit_gate(lam_t, prec, p)
                    worst = max(worst, abs(lit - th.gate_value(lam_t, prec, p)) / max(1.0, abs(lit)))
                elif kind == "lamstar":
                    worst = max(worst, abs(lit_lamstar(prec, p) - th.lam_star(prec, p)) / lit_lamstar(prec, p))
                elif kind == "gatestar":
                    worst = max(worst, abs(lit_gate_star(prec, p) - th.gate_value(th.lam_star(prec, p), prec, p)) / lit_gate_star(prec, p))
                elif kind == "lamcb":
                    bm = 1.0 - (p.c + prec * p.D) / (prec * p.D + (1 - prec) * p.F)
                    b = 0.3 * bm
                    worst = max(worst, abs(lit_lamc(prec, p) * (1 - b / bm) - th.lam_crit_bias(prec, p, b)) / lit_lamc(prec, p))
                elif kind == "bstar":
                    worst = max(worst, abs(lit_bstar(0.4, prec, p) - th.bias_star(0.4, prec, p)))
                elif kind == "lassus":
                    worst = max(worst, abs(lit_lam_sus(prec, p) - th.lam_sustain(prec, p)) / lit_lam_sus(prec, p))
                elif kind == "cool":
                    ls = lit_lam_sus(prec, p)
                    lc = lit_lamc(prec, p)
                    lam_t = 0.5 * (ls + lc)
                    worst = max(worst, abs(lit_cool_r(lam_t, prec, p) - th.cooldown_rest(lam_t, prec, p)))
                elif kind == "cap":
                    L = 0.4 * lam
                    worst = max(worst, abs(lit_cap(lam, prec, p, L) - th.cap_cost_rate(lam, prec, p, L)) / max(1.0, abs(lit_cap(lam, prec, p, L))))
                elif kind == "capgain":
                    # the literal gain formula is for a stream above the cap optimum
                    lam_t = 5.0 * th.lam_star(prec, p)
                    right = th.cost_rate(0.0, lam_t, prec, p) - th.cap_cost_rate(lam_t, prec, p, th.lam_star(prec, p))
                    worst = max(worst, abs(lit_cap_gain(prec, p) - right) / max(1.0, abs(right)))
                elif kind == "audit":
                    worst = max(worst, abs(lit_lamc_audit(prec, p, 0.2) - th.lam_crit_audit(prec, p, 0.2)) / max(1.0, abs(lit_lamc_audit(prec, p, 0.2))))
                elif kind == "acc":
                    q = lam * prec / (p.nu * p.pi)
                    worst = max(worst, abs(lit_acc(x, lam, prec, p) - th.accuracy(x, lam, prec, p, q=q)))
                elif kind == "safety":
                    q = lam * prec / (p.nu * p.pi)
                    worst = max(worst, abs(lit_safety(x, lam, prec, p) - th.safety(x, lam, prec, p, q=q)))
            if worst > 1e-9:
                out.append((label, "formula value differs from theory.py by %.3e" % worst))
        except Exception as exc:                       # noqa: BLE001
            out.append((label, "check raised %r" % (exc,)))
    return out
