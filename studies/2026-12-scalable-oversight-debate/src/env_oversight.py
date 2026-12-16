"""WeakToStrongOversightEnv: protocol comparison on an accuracy-cost Pareto.

Sequential oversight episode
----------------------------
``N`` items arrive one at a time.  Each carries a confidence ``p`` of the strong
student, drawn on arrival from U[1/2, 1] (calibrated: P(correct | p) = p).  The
supervisor can buy a label for that item from a menu:

    direct       accuracy pi_w (weak supervisor)      cost 0
    debate d     accuracy P_d(o)                       cost d
    cross d      accuracy P_d with v_x > v             cost 2 d
    oracle       accuracy 1                            cost c_O

A calibrated student keeps the better of the two independent sources, so the
accuracy on that item is ``max(p, a)`` and the expected accuracy of a *uniform*
label ``a`` is ``theory.w2s_accuracy(a) = a^2 - a + 1`` for p ~ U[1/2, 1]: the
weak-to-strong (W2S) layer is free and recovers ``(1-a)^2`` over naive
imitation.

Three benchmarks
----------------
* ``uniform_pareto`` -- closed-form accuracy and cost of each uniform protocol,
  with its non-dominated frontier.
* ``solve_dp``       -- exact finite-horizon expected DP over
  ``(items left, budget units)`` given the arriving confidence bin: the optimal
  adaptive allocation.
* ``run_ucb``        -- a learning agent: UCB1 over a confidence-gated policy
  class (protocol ``j`` bought iff ``p < theta``), which is the structure the DP
  selects, vectorised over ``S`` seeds and evaluated on the true episode payoff.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np

import theory as th


@dataclass(frozen=True)
class W2SParams:
    n_items: int = 12
    pi_w: float = 0.60        # direct weak-supervision label accuracy
    k: int = 8                # debate depth menu = 1..k
    v: float = 0.70           # verification power (debate)
    o: float = 0.30           # obfuscation of the deceptive side
    v_x: float = 0.85         # verification power under cross-examination
    c_oracle_cost: int = 20   # cost of the truth oracle per item
    budget: int = 24          # total budget in cost units
    lo: float = 0.5
    hi: float = 1.0
    n_bins: int = 20


def label_menu(p: W2SParams) -> List[Dict]:
    """(name, accuracy, cost) menu, including the no-cost direct label."""
    menu = [{"name": "direct", "acc": float(p.pi_w), "cost": 0}]
    for d in range(1, p.k + 1):
        acc = th.exact_accuracy(d, *th.tilt(p.v, p.o)[:2], p.pi_w)
        menu.append({"name": f"debate{d}", "acc": acc, "cost": d})
    for d in range(1, p.k + 1):
        acc = th.exact_accuracy(d, *th.tilt(p.v_x, p.o)[:2], p.pi_w)
        menu.append({"name": f"cross{d}", "acc": acc, "cost": 2 * d})
    menu.append({"name": "oracle", "acc": 1.0, "cost": p.c_oracle_cost})
    return menu


def bin_centres(p: W2SParams) -> np.ndarray:
    edges = np.linspace(p.lo, p.hi, p.n_bins + 1)
    return 0.5 * (edges[:-1] + edges[1:])


# ---------------------------------------------------------------------------
# exact DP: optimal adaptive allocation
# ---------------------------------------------------------------------------
def solve_dp(p: W2SParams, menu: List[Dict] | None = None) -> Dict:
    """Exact finite-horizon expected DP over (items left, budget units)."""
    if menu is None:
        menu = label_menu(p)
    acc = np.array([m["acc"] for m in menu])
    cost = np.array([m["cost"] for m in menu], dtype=int)
    bins = bin_centres(p)
    nb = len(bins)
    N, U = int(p.n_items), int(p.budget)
    V = np.zeros((N + 1, U + 1))
    pol = np.zeros((N + 1, U + 1, nb), dtype=int)
    for i in range(1, N + 1):
        for u in range(U + 1):
            total = 0.0
            for b in range(nb):
                vals = np.maximum(bins[b], acc) + V[i - 1, u - np.minimum(cost, u)]
                vals = np.where(cost <= u, vals, -np.inf)
                j = int(np.argmax(vals))
                pol[i, u, b] = j
                total += vals[j]
            V[i, u] = total / nb
    opt = pol[N, U, :]
    # Exact forward evaluation of the DP policy: expected total spend under the
    # confidence-bin distribution.  This replaces the old proxy
    # mean(first-action cost) * N, which ignored the remaining budget and the
    # state-dependent policy (M6).
    C = np.zeros((N + 1, U + 1))
    for i in range(1, N + 1):
        for u in range(U + 1):
            tot = 0.0
            for b in range(nb):
                j = int(pol[i, u, b])
                cj = int(cost[j])
                tot += cj + C[i - 1, u - cj]
            C[i, u] = tot / nb
    return {"value": float(V[N, U]), "mean_accuracy": float(V[N, U]) / N,
            "pol": pol, "V": V, "menu": menu, "bins": bins,
            "opt_options": [menu[j]["name"] for j in opt],
            "opt_costs": [menu[j]["cost"] for j in opt],
            "expected_spend": float(C[N, U]),
            "expected_spend_per_item": float(C[N, U]) / N,
            "spent": float(C[N, U])}


def forward_simulate_dp(p: W2SParams, menu: List[Dict] | None = None,
                        S: int = 20000, seed: int = 20261216) -> Dict:
    """Monte-Carlo forward simulation of the exact DP policy.

    Confidence is drawn uniformly from the same bins used by ``solve_dp``; the
    returned mean spend checks the exact forward expectation.
    """
    if menu is None:
        menu = label_menu(p)
    dp = solve_dp(p, menu)
    pol = dp["pol"]
    bins = dp["bins"]
    cost = np.array([m["cost"] for m in menu], dtype=int)
    acc = np.array([m["acc"] for m in menu], float)
    rng = np.random.default_rng(seed)
    bidx = rng.integers(0, len(bins), size=(S, p.n_items))
    spent = np.zeros(S)
    accuracy = np.zeros(S)
    for s in range(S):
        u = int(p.budget)
        for t in range(p.n_items):
            i_left = p.n_items - t
            b = int(bidx[s, t])
            j = int(pol[i_left, u, b])
            spent[s] += cost[j]
            u -= int(cost[j])
            accuracy[s] += max(bins[b], acc[j])
    return {"spent": spent, "accuracy": accuracy / p.n_items,
            "mean_spend": float(spent.mean()),
            "mean_accuracy": float(accuracy.mean()) / p.n_items,
            "min_spend": float(spent.min()), "max_spend": float(spent.max()),
            "S": S, "seed": seed}


def _gated_accuracy(theta: float, a: float, p: W2SParams, mc: int = 0) -> float:
    """E_p[max(p, a) 1{p<theta} + p 1{p>=theta}] for p ~ U[lo, hi]."""
    lo, hi = p.lo, p.hi
    th_ = min(max(theta, lo), hi)
    width = hi - lo
    # integral of max(p,a) on [lo, th_]
    cut = min(max(a, lo), th_)
    part = (cut - lo) * a + 0.5 * (th_ * th_ - cut * cut)
    # integral of p on [th_, hi]
    part += 0.5 * (hi * hi - th_ * th_)
    return part / width
def gated_cost(theta: float, cost: float, p: W2SParams) -> float:
    """Expected cost per item of the gated policy: F(theta) * cost."""
    f = min(max((theta - p.lo) / (p.hi - p.lo), 0.0), 1.0)
    return f * cost


def simulate_gated(p: W2SParams, protocol: Dict, theta: float, S: int = 2000,
                   seed: int = 20261216) -> Dict:
    """Monte-Carlo value of one gated policy with the budget enforced path-wise.

    An item whose ``p < theta`` is bought from the protocol while the remaining
    budget can pay for it; otherwise the free direct label is used.
    """
    rng = np.random.default_rng(seed)
    conf = rng.uniform(p.lo, p.hi, size=(S, p.n_items))
    budget = np.full(S, float(p.budget))
    acc = np.zeros(S)
    costd = np.zeros(S)
    for i in range(p.n_items):
        gate = (conf[:, i] < theta) & (budget >= protocol["cost"])
        acc += np.where(gate, np.maximum(conf[:, i], protocol["acc"]), conf[:, i])
        budget -= np.where(gate, protocol["cost"], 0.0)
        costd += np.where(gate, protocol["cost"], 0.0)
    return {"acc": acc / p.n_items, "cost": costd / p.n_items, "S": S}


def run_ucb(p: W2SParams, T: int = 2000, S: int = 30, seed: int = 20261216,
            menu: List[Dict] | None = None, n_theta: int = 10,
            ucb_c: float = 2e-3) -> Dict:
    """UCB1 over the confidence-gated policy class (protocol, theta).

    An arm buys protocol ``j`` (accuracy a_j, cost c_j) on every item whose
    confidence is below ``theta`` while the remaining episode budget pays for
    it, and the free direct label otherwise.
    """
    if menu is None:
        menu = label_menu(p)
    thetas = np.linspace(p.lo, p.hi, n_theta + 1)[:-1] + 0.5 * (p.hi - p.lo) / n_theta
    arms = [(j, float(th_)) for j in range(len(menu)) for th_ in thetas]
    n_arm = len(arms)
    rng = np.random.default_rng(seed)
    sums = np.zeros((S, n_arm))
    counts = np.zeros((S, n_arm))
    t_w = int(round(T * (1.0 - 0.25)))
    W = max(1, T - t_w)
    win_acc = np.zeros(S)
    win_cost = np.zeros(S)
    for t in range(T):
        if t < n_arm:
            a_idx = np.full(S, t)
        else:
            mean = sums / np.maximum(counts, 1.0)
            bonus = np.sqrt(ucb_c * np.log(t + 1.0) / np.maximum(counts, 1.0))
            a_idx = np.argmax(mean + bonus, axis=1)
        conf = rng.uniform(p.lo, p.hi, size=(S, p.n_items))
        acc_e = np.zeros(S)
        cost_e = np.zeros(S)
        for s in range(S):
            j, th_ = arms[int(a_idx[s])]
            m = menu[j]
            budget = float(p.budget)
            acc = 0.0
            spent = 0.0
            for i in range(p.n_items):
                if conf[s, i] < th_ and budget >= m["cost"]:
                    acc += max(conf[s, i], m["acc"])
                    budget -= m["cost"]
                    spent += m["cost"]
                else:
                    acc += conf[s, i]
            acc_e[s] = acc / p.n_items
            cost_e[s] = spent / p.n_items
        sums[np.arange(S), a_idx] += acc_e
        counts[np.arange(S), a_idx] += 1.0
        if t >= t_w:
            win_acc += acc_e
            win_cost += cost_e
    best_arm = (sums / np.maximum(counts, 1.0)).argmax(axis=1)
    return {"S": S, "T": T, "seed": seed, "arms": arms, "menu": menu,
            "theta": [float(z) for z in thetas],
            "mean_accuracy": win_acc / W, "cost_per_item": win_cost / W,
            "best_arm": [arms[int(i)] for i in best_arm],
            "sums": sums, "counts": counts}


def summarise_ucb(out: Dict) -> Dict:
    S = out["S"]
    se = lambda x: float(np.std(x, ddof=1) / np.sqrt(S)) if S > 1 else 0.0  # noqa: E731
    j, th_ = out["best_arm"][0]
    m = out["menu"][j]
    return {"mean_accuracy": float(np.mean(out["mean_accuracy"])),
            "acc_se": se(out["mean_accuracy"]),
            "cost_per_item": float(np.mean(out["cost_per_item"])),
            "best_protocol": m["name"], "best_theta": th_,
            "best_label_acc": m["acc"], "best_cost": m["cost"],
            "best_arm_share": float(np.mean([1.0 if b == out["best_arm"][0] else 0.0
                                             for b in out["best_arm"]]))}


def best_gated(p: W2SParams, menu: List[Dict] | None = None, n_theta: int = 10,
               S: int = 4000, seed: int = 20261216) -> Dict:
    """Best confidence-gated policy by exhaustive Monte-Carlo evaluation."""
    if menu is None:
        menu = label_menu(p)
    thetas = np.linspace(p.lo, p.hi, n_theta + 1)[:-1] + 0.5 * (p.hi - p.lo) / n_theta
    best = {"acc": -1.0}
    for m in menu:
        for th_ in thetas:
            r = simulate_gated(p, m, float(th_), S=S, seed=seed)
            a = float(r["acc"].mean())
            if a > best["acc"]:
                best = {"acc": a, "protocol": m["name"], "theta": float(th_),
                        "label_acc": m["acc"], "cost": m["cost"],
                        "cost_per_item": float(r["cost"].mean()),
                        "se": float(r["acc"].std(ddof=1) / np.sqrt(S))}
    return best


def uniform_pareto(p: W2SParams, menu: List[Dict] | None = None) -> Dict:
    """Closed-form (cost per item, expected accuracy) of each uniform protocol."""
    if menu is None:
        menu = label_menu(p)
    pts = []
    for m in menu:
        pts.append({"name": m["name"], "cost": float(m["cost"]),
                    "acc": th.w2s_accuracy(m["acc"], p.lo, p.hi),
                    "label_acc": float(m["acc"])})
    idx = th.pareto_front([q["cost"] for q in pts], [q["acc"] for q in pts])
    return {"points": pts, "frontier_idx": idx}


if __name__ == "__main__":
    p = W2SParams()
    dp = solve_dp(p)
    print("DP per item", round(dp["mean_accuracy"], 4))
    print("DP options", dp["opt_options"])
    print("best gated", best_gated(p))
    par = uniform_pareto(p)
    print("frontier", [(par["points"][i]["name"], par["points"][i]["cost"],
                        round(par["points"][i]["acc"], 4)) for i in par["frontier_idx"]])
    o = run_ucb(p, T=800, S=10)
    print("UCB", summarise_ucb(o))
