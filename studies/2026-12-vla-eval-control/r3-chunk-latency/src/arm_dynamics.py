"""Nonlinear planar 2-link manipulator: rigid-body dynamics, RK4 and diagnostics.

This module is the nonlinear plant used for the robustness study of the R3
manuscript.  It is deliberately small and explicit so that every term of the
equation of motion can be checked against an independent numerical
computation (see ``tests/test_arm.py``).

Model
-----
Two links of lengths ``l1, l2`` with point masses ``m1, m2`` at the distal ends,
moving in a vertical plane under gravity ``g``.  The joint angles ``q1, q2`` are
measured from the horizontal axis, so the arm hangs at ``q = -pi/2`` and the
gravity torque is maximal at ``q = 0``.  With

    a = (m1 + m2) l1^2 + m2 l2^2,   b = m2 l1 l2,   c = m2 l2^2,
    s2 = sin q2,  c2 = cos q2,

the equation of motion is ``M(q) qdd + C(q, qd) qd + g(q) = tau`` with

    M(q) = [[a + 2 b c2,  c + b c2],
            [c + b c2,    c       ]]

    C(q, qd) = s2 * [[-b qd2, -b (qd1 + qd2)],
                     [ b qd1,  0           ]]

    g(q) = [[(m1+m2) g l1 cos q1 + m2 g l2 cos(q1+q2)],
            [                         m2 g l2 cos(q1+q2)]]

``C`` is the Christoffel form, so ``Mdot(q, qd) - 2 C(q, qd)`` is skew-symmetric
and the free system conserves ``E = 0.5 qd^T M qd + V(q)`` with
``V(q) = (m1+m2) g l1 sin q1 + m2 g l2 sin(q1+q2)``; both properties are tested.

Control
-------
The joint loop is the same PD law as the linear plant of ``sim_core``:

    tau = Kp (a - q) - Kd qd          (+ g(q) when gravity is compensated),

so the two plants differ only by the nonlinear terms, never by the controller.
Gains are taken from the diagonal inertia at a reference pose ``q_ref``:

    Kp_j = M_jj(q_ref) omega_j^2,    Kd_j = 2 zeta_j omega_j M_jj(q_ref),

so that the decoupled (diagonal) estimate of the closed-loop bandwidth at
``q_ref`` is the one of the linear plant.  Inertial coupling still moves the true
(modal) frequencies away from that estimate, and they vary with configuration;
``modal_frequencies`` measures exactly that.

ABI
---
Every function is vectorised over a leading batch axis: ``q``, ``qd``, ``tau``
and ``a`` have shape ``(N, 2)``, matrices have shape ``(N, 2, 2)``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Tuple

import numpy as np

ARM_L = (0.35, 0.30)
ARM_M = (1.2, 0.6)
GRAV = 9.81
ARM_Q_REF = (0.5, 0.35)


@dataclass(frozen=True)
class TwoLinkArm:
    """Planar 2-link arm with point masses at the distal ends."""

    l1: float = ARM_L[0]
    l2: float = ARM_L[1]
    m1: float = ARM_M[0]
    m2: float = ARM_M[1]
    g: float = GRAV

    # -- coefficients ------------------------------------------------------
    @property
    def a(self) -> float:
        return (self.m1 + self.m2) * self.l1**2 + self.m2 * self.l2**2

    @property
    def b(self) -> float:
        return self.m2 * self.l1 * self.l2

    @property
    def c(self) -> float:
        return self.m2 * self.l2**2

    # -- kinematics / inertia ---------------------------------------------
    def mass_matrix(self, q: np.ndarray) -> np.ndarray:
        q2 = q[:, 1]
        c2 = np.cos(q2)
        m11 = self.a + 2.0 * self.b * c2
        m12 = self.c + self.b * c2
        m22 = np.full_like(m11, self.c)
        return np.stack([np.stack([m11, m12], axis=-1),
                         np.stack([m12, m22], axis=-1)], axis=-2)

    def mass_matrix_dot(self, q: np.ndarray, qd: np.ndarray) -> np.ndarray:
        q2, qd2 = q[:, 1], qd[:, 1]
        d = -self.b * np.sin(q2) * qd2
        zero = np.zeros_like(d)
        m11, m12, m22 = 2.0 * d, d, zero
        return np.stack([np.stack([m11, m12], axis=-1),
                         np.stack([m12, m22], axis=-1)], axis=-2)

    def coriolis_matrix(self, q: np.ndarray, qd: np.ndarray) -> np.ndarray:
        s = -self.b * np.sin(q[:, 1])
        qd1, qd2 = qd[:, 0], qd[:, 1]
        c11 = s * qd2
        c12 = s * (qd1 + qd2)
        c21 = -s * qd1
        c22 = np.zeros_like(c11)
        return np.stack([np.stack([c11, c12], axis=-1),
                         np.stack([c21, c22], axis=-1)], axis=-2)

    def coriolis_vector(self, q: np.ndarray, qd: np.ndarray) -> np.ndarray:
        """C(q, qd) qd: the term the closed form of Sec. 3 abbreviates."""
        s = -self.b * np.sin(q[:, 1])
        qd1, qd2 = qd[:, 0], qd[:, 1]
        return np.stack([s * qd2 * qd1 + s * (qd1 + qd2) * qd2,
                         -s * qd1 * qd1], axis=-1)

    # -- gravity / energy -------------------------------------------------
    def gravity_vector(self, q: np.ndarray) -> np.ndarray:
        q1, q2 = q[:, 0], q[:, 1]
        g1 = ((self.m1 + self.m2) * self.g * self.l1 * np.cos(q1)
              + self.m2 * self.g * self.l2 * np.cos(q1 + q2))
        g2 = self.m2 * self.g * self.l2 * np.cos(q1 + q2)
        return np.stack([g1, g2], axis=-1)

    def potential_energy(self, q: np.ndarray) -> np.ndarray:
        q1, q2 = q[:, 0], q[:, 1]
        return ((self.m1 + self.m2) * self.g * self.l1 * np.sin(q1)
                + self.m2 * self.g * self.l2 * np.sin(q1 + q2))

    def kinetic_energy(self, q: np.ndarray, qd: np.ndarray) -> np.ndarray:
        return 0.5 * np.einsum("ni,nij,nj->n", qd, self.mass_matrix(q), qd)

    def energy(self, q: np.ndarray, qd: np.ndarray) -> np.ndarray:
        return self.kinetic_energy(q, qd) + self.potential_energy(q)

    # -- control and dynamics ---------------------------------------------
    def torque(self, q, qd, a, Kp, Kd, gravity_comp: bool = True) -> np.ndarray:
        tau = Kp * (a - q) - Kd * qd
        if gravity_comp:
            tau = tau + self.gravity_vector(q)
        return tau

    def acceleration(self, q, qd, a, Kp, Kd, gravity_comp: bool = True,
                     inertia: str = "config", coriolis: bool = True) -> np.ndarray:
        """Joint acceleration of the closed loop under the PD law.

        The plant is ``M(q) qdd = tau - C(q,qd) qd - g(q)``; the PD law supplies
        ``tau = Kp (a - q) - Kd qd`` and the compensation feedforward adds
        ``g(q)`` to it, so with compensation the gravity term cancels.  The
        ``inertia='const'`` ablation replaces ``M(q)`` by its reference-pose
        diagonal and drops the Coriolis and gravity terms, which makes the arm a
        linear plant identical to the one of ``sim_core`` (a consistency check).
        """
        tau = Kp * (a - q) - Kd * qd
        if gravity_comp:
            tau = tau + self.gravity_vector(q)
        if inertia == "config":
            M = self.mass_matrix(q)
            nud = self.coriolis_vector(q, qd) if coriolis else np.zeros_like(q)
            r = tau - nud - self.gravity_vector(q)
        elif inertia == "const":
            M = np.broadcast_to(self.const_mass(), (q.shape[0], 2, 2))
            r = tau
        else:
            raise ValueError(f"unknown inertia mode {inertia!r}")
        m11, m12 = M[:, 0, 0], M[:, 0, 1]
        m22 = M[:, 1, 1]
        det = m11 * m22 - m12 * m12
        acc = np.stack([(m22 * r[:, 0] - m12 * r[:, 1]) / det,
                        (m11 * r[:, 1] - m12 * r[:, 0]) / det], axis=-1)
        return acc

    def const_mass(self) -> np.ndarray:
        """Diagonal inertia at the reference pose (the linear-equivalent plant)."""
        return np.diag(_mass_diag_at_ref(self))

    # -- integrator --------------------------------------------------------
    def rk4_step(self, q, qd, a, dt, Kp, Kd, gravity_comp: bool = True,
                 inertia: str = "config", coriolis: bool = True):
        """One classical RK4 step of the closed loop, command held over ``dt``."""
        def f(qq, vv):
            return vv, self.acceleration(qq, vv, a, Kp, Kd, gravity_comp,
                                         inertia, coriolis)

        k1q, k1v = f(q, qd)
        k2q, k2v = f(q + 0.5 * dt * k1q, qd + 0.5 * dt * k1v)
        k3q, k3v = f(q + 0.5 * dt * k2q, qd + 0.5 * dt * k2v)
        k4q, k4v = f(q + dt * k3q, qd + dt * k3v)
        q_new = q + (dt / 6.0) * (k1q + 2 * k2q + 2 * k3q + k4q)
        v_new = qd + (dt / 6.0) * (k1v + 2 * k2v + 2 * k3v + k4v)
        return q_new, v_new

    def step(self, q, qd, a, h, Kp, Kd, n_sub: int = 8,
             gravity_comp: bool = True, inertia: str = "config",
             coriolis: bool = True):
        """Advance one control period with ``n_sub`` RK4 sub-steps."""
        dt = h / float(n_sub)
        for _ in range(int(n_sub)):
            q, qd = self.rk4_step(q, qd, a, dt, Kp, Kd, gravity_comp,
                                  inertia, coriolis)
        return q, qd


# ---------------------------------------------------------------------------
# Gains, bandwidth and coupling diagnostics
# ---------------------------------------------------------------------------
def _mass_diag_at_ref(arm: TwoLinkArm, q_ref: Tuple[float, float] = ARM_Q_REF) -> np.ndarray:
    q = np.array(q_ref, dtype=float)[None, :]
    return np.diag(arm.mass_matrix(q)[0])


def nominal_gains(omega: Tuple[float, float], zeta: Tuple[float, float],
                  arm: TwoLinkArm = TwoLinkArm(),
                  q_ref: Tuple[float, float] = ARM_Q_REF) -> Tuple[np.ndarray, np.ndarray]:
    """PD gains from the diagonal inertia at ``q_ref`` (see module docstring)."""
    m_ref = _mass_diag_at_ref(arm, q_ref)
    om = np.asarray(omega, dtype=float)
    ze = np.asarray(zeta, dtype=float)
    Kp = m_ref * om**2
    Kd = 2.0 * ze * om * m_ref
    return Kp, Kd


def const_mass_diag(arm: TwoLinkArm = TwoLinkArm(),
                    q_ref: Tuple[float, float] = ARM_Q_REF) -> np.ndarray:
    """Diagonal inertia at the reference pose (the 'linear-equivalent' plant)."""
    return _mass_diag_at_ref(arm, q_ref)


def modal_frequencies(q, Kp: np.ndarray, arm: TwoLinkArm = TwoLinkArm()) -> np.ndarray:
    """Undamped modal frequencies (Hz) of the PD loop at configuration ``q``.

    Solves ``det(Kp - w^2 M(q)) = 0``; returns the sorted frequencies in Hz for
    each row of ``q`` (shape ``(N, 2)``).
    """
    out = []
    for qi in np.atleast_2d(q):
        M = arm.mass_matrix(qi[None, :])[0]
        ev = np.linalg.eigvals(np.linalg.solve(M, np.diag(Kp))).real
        out.append(np.sqrt(np.clip(np.sort(ev), 0.0, None)) / (2.0 * math.pi))
    return np.array(out)


def coupling_ratio(q, arm: TwoLinkArm = TwoLinkArm()) -> np.ndarray:
    """|m12| / sqrt(m11 m22): how strongly the two joints share inertia."""
    M = arm.mass_matrix(np.atleast_2d(q))
    return np.abs(M[:, 0, 1]) / np.sqrt(M[:, 0, 0] * M[:, 1, 1])


def condition_number(q, arm: TwoLinkArm = TwoLinkArm()) -> np.ndarray:
    M = arm.mass_matrix(np.atleast_2d(q))
    ev = np.linalg.eigvalsh(M)
    return ev[:, -1] / ev[:, 0]


def gravity_droop(q, Kp: np.ndarray, arm: TwoLinkArm = TwoLinkArm()) -> np.ndarray:
    """Quasi-static PD error without gravity compensation: solve g(q) = Kp (a - q).

    The command ``a`` equals ``q`` for a settled loop, so the steady state a
    compensated loop reaches is offset by ``Kp^{-1} g(q)``; the returned value is
    the offset that a loop *without* compensation shows at the pose ``q``.
    """
    return arm.gravity_vector(np.atleast_2d(q)) / Kp


def static_equilibrium(a, Kp, arm: TwoLinkArm = TwoLinkArm(), iters: int = 200):
    """Solve ``Kp (a - q) = g(q)`` by fixed-point iteration (PD without comp)."""
    q = np.atleast_2d(a).astype(float).copy()
    for _ in range(iters):
        q = np.atleast_2d(a) - arm.gravity_vector(q) / Kp
    return q
