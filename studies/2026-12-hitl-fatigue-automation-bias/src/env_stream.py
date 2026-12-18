"""Environment 2 — discrete-event multi-task escalation stream.

A case stream (Poisson, rate nu) is screened by the AI.  A hazard case draws a
Pareto(alpha) score L = U^{-1/alpha}; a benign case draws Pareto(1) L = U^{-1}.
The AI alerts when L >= 1/f, which realises the power-law ROC q = f^alpha exactly:
P(L >= 1/f | hazard) = f^alpha,  P(L >= 1/f | benign) = f.

Each alerted case is processed by the policy under test:
  all    - every alert goes to the human approver;
  sel    - alerts with L in [1/f, 1/u) are escalated to the human, higher scores are
           auto-acted (selective escalation of the uncertain band);
  cap    - a random fraction min(1, Lambda/lambda) of alerts is reviewed, the rest is
           auto-acted (alert budget cap);
  rot    - the alert stream is split at random across k approvers (rotation);
  audit  - every alert goes to the human and an independent blind audit re-checks a
           random fraction a of all alerts (errors on audited alerts are caught).

The approver's attention share x follows the same best-response step per processed
alert,  x <- x + eta x(1-x) [ (1-b) v(x, lam_h) - theta_h ],  with the tier's own
stream rate and threshold.  Every decision is realised (Bernoulli draws), and the
harms D (missed hazard), F (false alarm acted on), c (verification), c_audit (audit)
are accumulated.  The simulator never evaluates a closed-form threshold.
"""

from __future__ import annotations

import numpy as np

from theory import Params


def _prec_tier(f: float, u: float, p: Params) -> tuple[float, float]:
    """Uncertain band [1/f, 1/u): returns (escalated rate, precision of the band)."""
    q_hi, q_lo = f ** p.alpha, u ** p.alpha
    haz = p.pi * (q_hi - q_lo)
    ben = (1.0 - p.pi) * (f - u)
    rate = p.nu * (haz + ben)
    return rate, haz / (haz + ben)


def simulate(hyper: dict, n_seeds: int, seed: int) -> dict:
    """Run one condition over ``n_seeds`` seeds (one shift each)."""
    p = Params()
    policy = hyper["policy"]
    f = float(hyper["f"])
    horizon = float(hyper.get("horizon", 40.0))
    eta = float(hyper.get("eta", 0.5))
    x0 = float(hyper.get("x0", 0.95))
    b = float(hyper.get("b", 0.0))
    q_ai = f ** p.alpha
    lam = p.nu * (p.pi * q_ai + (1.0 - p.pi) * f)
    prec = (p.pi * q_ai) / (p.pi * q_ai + (1.0 - p.pi) * f)

    # ---- policy geometry -----------------------------------------------------
    k_rot = 1
    theta_h = (p.c + prec * p.D) / (prec * p.D + (1.0 - prec) * p.F)
    lam_h = lam
    prec_h = prec
    if policy == "sel":
        u = float(hyper["u"])
        lam_h, prec_h = _prec_tier(f, u, p)
        theta_h = (p.c + prec_h * p.D) / (prec_h * p.D + (1.0 - prec_h) * p.F)
        if not (0.0 < u < f):
            raise ValueError("sel needs 0 < u < f")
    elif policy == "cap":
        budget = float(hyper["budget"])
        frac = min(1.0, budget / lam)
        lam_h = frac * lam
        theta_h = (p.c + prec * p.D) / (prec * p.D + (1.0 - prec) * p.F)
    elif policy == "rot":
        k_rot = int(hyper["k"])
        lam_h = lam / k_rot
        theta_h = (p.c + prec * p.D) / (prec * p.D + (1.0 - prec) * p.F)
    elif policy == "audit":
        a = float(hyper["audit"])
        theta_h = (prec * p.D + p.c / (1.0 - a)) / (prec * p.D + (1.0 - prec) * p.F)
    elif policy != "all":
        raise ValueError(policy)

    T = p.T
    rng = np.random.default_rng(seed)
    S = n_seeds
    n_cases = rng.poisson(p.nu * horizon, size=S)
    nmax = int(n_cases.max()) if S else 0

    # pre-generate the case stream (hazard, uniform score)
    haz = rng.random((S, nmax)) < p.pi
    U = rng.random((S, nmax))
    alert = U >= 0.0  # placeholder, replaced below
    # score L: hazard Pareto(alpha) -> U^{-1/alpha}; benign Pareto(1) -> U^{-1}
    with np.errstate(divide="ignore"):
        logL = np.where(haz, -np.log(U) / p.alpha, -np.log(U))
    alert = logL >= np.log(1.0 / f)
    # decision draws
    U_dec = rng.random((S, nmax))
    U_succ = rng.random((S, nmax))
    U_cap = rng.random((S, nmax))
    U_rot = rng.random((S, nmax))
    U_aud = rng.random((S, nmax))

    x = np.full((S, k_rot), x0)
    total_cost = np.zeros(S)
    n_correct = np.zeros(S)
    n_hazard = np.zeros(S)
    n_hazard_ok = np.zeros(S)
    n_alerts = np.zeros(S)
    n_verified = np.zeros(S)
    n_errors = np.zeros(S)
    late_mask_i = np.floor(0.25 * n_cases).astype(int)
    c_late = np.zeros(S)
    correct_late = np.zeros(S)
    n_cases_late = np.zeros(S)
    haz_late = np.zeros(S)
    haz_ok_late = np.zeros(S)
    x_late_sum = np.zeros(S)
    n_late = np.zeros(S)

    a_aud = float(hyper.get("audit", 0.0)) if policy == "audit" else 0.0
    c_audit = p.c * 10.0 if policy == "audit" else 0.0   # 30 with the baseline c = 3
    budget = float(hyper["budget"]) if policy == "cap" else None

    for i in range(nmax):
        live = i < n_cases
        h = haz[:, i]
        al = alert[:, i] & live
        n_hazard += live & h
        n_alerts += al

        cost = np.zeros(S)
        correct = np.zeros(S)

        # ---- cleared by the AI (no alert): hazard missed -> D ----------------
        miss = live & (~al) & h
        cost += miss * p.D
        correct += live & (~al) & (~h)

        if policy == "sel":
            u = float(hyper["u"])
            in_band = al & (logL[:, i] < np.log(1.0 / u))
            confident = al & (~in_band)
            # confident alerts auto-acted: false alarm costs F
            cost += confident * (~h) * p.F
            correct += confident * h
            to_human = in_band
        elif policy == "cap":
            to_human = al & (U_cap[:, i] < min(1.0, budget / lam))
            cost += (al & (~to_human)) * (~h) * p.F
            correct += (al & (~to_human)) * h
        elif policy == "rot":
            to_human = al
            owner = np.floor(U_rot[:, i] * k_rot).astype(int)
            owner = np.clip(owner, 0, k_rot - 1)
        else:
            to_human = al

        # ---- human review of the alerts routed to the approver ---------------
        if policy == "rot":
            for j in range(k_rot):
                sel = to_human & (owner == j)
                if not sel.any():
                    continue
                xj = x[:, j]
                v = xj / (xj + lam_h * T)
                verify = sel & (U_dec[:, i] < xj)
                succ = verify & (U_succ[:, i] < v)
                fail = verify & (~succ)
                stamp = sel & (~verify)
                cost += verify * p.c
                cost += fail * np.where(h, p.D, p.F)
                correct += succ + stamp * h
                cost += stamp * (~h) * p.F
                n_verified += verify
                n_errors += fail + stamp * (~h)
                delta = (1.0 - b) * v - theta_h
                x[:, j] = np.clip(xj + eta * xj * (1.0 - xj) * delta, 0.0, 1.0)
        else:
            sel = to_human
            if sel.any():
                v = x[:, 0] / (x[:, 0] + lam_h * T)
                verify = sel & (U_dec[:, i] < x[:, 0])
                succ = verify & (U_succ[:, i] < v)
                fail = verify & (~succ)
                stamp = sel & (~verify)
                cost += verify * p.c
                err = fail * np.where(h, p.D, p.F) + stamp * (~h) * p.F
                if policy == "audit":
                    audited = sel & (U_aud[:, i] < a_aud)
                    caught = audited & (fail | (stamp & (~h)))
                    cost += audited * c_audit
                    err = err * (~caught)
                cost += err
                correct += succ + stamp * h
                n_verified += verify
                n_errors += fail + stamp * (~h)
                delta = (1.0 - b) * v - theta_h
                x[:, 0] = np.clip(x[:, 0] + eta * x[:, 0] * (1.0 - x[:, 0]) * delta, 0.0, 1.0)

        n_correct += correct
        n_hazard_ok += correct * h
        total_cost += cost
        late = live & (i >= late_mask_i)
        c_late += cost * late
        correct_late += correct * late
        n_cases_late += late
        haz_late += late & h
        haz_ok_late += (correct * h) * late
        x_late_sum += x.mean(axis=1) * late
        n_late += late

    cost_rate = total_cost / horizon
    acc = n_correct / np.maximum(n_cases, 1)
    safety = n_hazard_ok / np.maximum(n_hazard, 1)
    late_h = np.maximum(horizon * n_late / np.maximum(n_cases, 1), 1e-9)
    return {
        "cost_rate_late": (c_late / late_h).tolist(),
        "accuracy_late": (correct_late / np.maximum(n_cases_late, 1)).tolist(),
        "safety_late": (haz_ok_late / np.maximum(haz_late, 1)).tolist(),
        "x_late": (x_late_sum / np.maximum(n_late, 1)).tolist(),
        "cost_rate": cost_rate.tolist(),
        "accuracy": acc.tolist(),
        "safety": safety.tolist(),
        "x_end": x[:, 0].tolist() if policy != "rot" else x.mean(axis=1).tolist(),
        "alerts": n_alerts.tolist(),
        "verified": n_verified.tolist(),
        "errors": n_errors.tolist(),
        "n_cases": n_cases.tolist(),
    }
