"""Impulse wheel performance: Pelton and Turgo velocity triangles, torque, power, efficiency.

Only the jet-to-blade momentum exchange is modelled here. Windage, bearings, belt and
generator losses belong to `hackallax.losses`. All quantities are SI:
speeds m/s, angles in degrees at the public interface, torque N m, power W, force N.

Sign conventions
----------------
* ``u`` (tangential) is positive in the direction of blade motion, ``a`` (axial for a
  Turgo, sideways/axial for a Pelton bucket exit) is positive in the jet's axial direction.
* U is the blade speed at the pitch (jet centreline) radius r = pitch_d / 2.
* Pelton: ``beta`` (``wheel_cfg.exit_angle_deg``) is the exit angle measured from full
  reversal, i.e. a 165 deg bucket has beta = 15 deg (design notes).
* Turgo: ``alpha`` is the jet angle to the wheel plane; ``beta1``/``beta2`` are relative flow
  angles measured from the wheel plane (tangential direction). beta2 is the blade exit angle;
  the relative exit velocity points backwards (against U).

Model (both wheels): Euler turbine equation with a relative-velocity retention factor k,
w2 = k w1 (Pelton bucket textbooks; e.g. NPTEL notes ch. 7.5,
https://archive.nptel.ac.in/content/storage2/courses/112104117/chapter_7/7_5.html).

    torque  T  = mdot * (c_u1 - c_u2) * r * capture
    power   P  = T * omega
    eta        = U (c_u1 - c_u2) / (c^2 / 2) * capture

``k`` may be a float or a callable ``k(w1)`` of the relative inlet speed [m/s] (e.g. a
roughness / Reynolds-dependent fit). ``capture`` is the optional "lost jet" multiplier
(fraction of the jet that is actually turned by a bucket), a float or a callable
``capture(U_over_c)``; see `hackallax.geometry.pelton_jet_capture`.

Turgo incidence model (assumption, the classic "shock loss" model): when the blade inlet
angle beta_b differs from the relative flow angle beta1 by d = beta1 - beta_b, only the
relative-velocity component along the blade inlet survives, w1 cos d; the normal component
is destroyed. The retained relative kinetic energy is therefore scaled by cos^2 d (i.e. the
energy loss fraction is sin^2 d). cos d is clipped at 0 (flow hitting the blade back).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Callable, Sequence

import numpy as np
from scipy.optimize import brentq, minimize_scalar

from .config import WheelConfig

KLike = float | Callable[[float], float]
CaptureLike = float | Callable[[float], float] | None


# ---- helpers ------------------------------------------------------------------

def _eval_k(k: KLike, w1):
    """Evaluate k as float or callable of relative inlet speed w1 [m/s]."""
    return k(np.abs(w1)) if callable(k) else k


def _eval_capture(capture: CaptureLike, U_over_c):
    if capture is None:
        return 1.0
    return capture(U_over_c) if callable(capture) else capture


def _wheel_type(wheel_cfg: WheelConfig | None, kind: str | None) -> str:
    t = (kind or (wheel_cfg.type if wheel_cfg is not None else "pelton")).lower()
    if t not in ("pelton", "turgo"):
        raise ValueError(f"unknown wheel type {t!r}; expected 'pelton' or 'turgo'")
    return t


def turgo_inlet_angle(U, c, alpha_deg: float = 20.0):
    """Relative inlet flow angle beta1 [deg] from the wheel plane for a Turgo.

    beta1 = atan(c sin a / (c cos a - U)); atan2 is used so U > c cos a gives > 90 deg.
    Design notes check (c = 466, a = 20 deg): 25.3 deg at U = 100, 22.9 at 60, 21.5 at 33.
    """
    a = np.radians(alpha_deg)
    return np.degrees(np.arctan2(c * np.sin(a), c * np.cos(a) - U))


def incidence_factor(beta1_deg, blade_inlet_deg: float | None):
    """Relative-speed retention due to incidence, cos(beta1 - beta_blade) clipped to [0, 1].

    Energy retention is the square of this (cos^2 model, see module docstring).
    None means a perfectly matched blade (factor 1).
    """
    if blade_inlet_deg is None:
        return 1.0
    return np.clip(np.cos(np.radians(beta1_deg - blade_inlet_deg)), 0.0, 1.0)


# ---- velocity triangles -------------------------------------------------------

@dataclass
class VelocityTriangle:
    """Inlet/outlet velocity triangles at the pitch radius (m/s, deg).

    Angles: alpha = absolute jet angle to the wheel plane (0 for Pelton);
    beta1/beta2 = relative flow angle from the wheel plane (Turgo) or, for Pelton,
    beta1 = 0 (head-on) and beta2 = exit angle from full reversal.
    exit_abs_angle_deg is the absolute exhaust direction in the stationary frame, measured
    from the +u (blade motion) direction towards +a (0 = forward with the wheel,
    90 = purely axial/sideways, 180 = straight back toward the nozzle).
    """
    type: str
    U: float
    c: float
    alpha_deg: float
    c_u1: float
    c_a1: float
    w_u1: float
    w_a1: float
    w1: float
    beta1_deg: float
    blade_inlet_deg: float | None
    incidence_deg: float
    k: float
    w2: float
    beta2_deg: float
    w_u2: float
    w_a2: float
    c_u2: float
    c_a2: float
    c2: float
    exit_abs_angle_deg: float
    delta_cu: float          # c_u1 - c_u2 [m/s]
    delta_ca: float          # c_a1 - c_a2 [m/s] (axial momentum change per kg, Turgo thrust)
    capture: float
    efficiency: float        # hydraulic (jet) efficiency incl. capture
    exhaust_ke_fraction: float  # c2^2 / c^2, leaving loss

    def as_dict(self) -> dict:
        return asdict(self)


def velocity_triangle(
    U: float,
    c: float,
    wheel_cfg: WheelConfig | None = None,
    *,
    kind: str | None = None,
    k: KLike | None = None,
    beta_deg: float | None = None,
    alpha_deg: float | None = None,
    blade_inlet_deg: float | None = None,
    capture: CaptureLike = None,
) -> VelocityTriangle:
    """Velocity triangles for a Pelton or Turgo at blade speed U and jet speed c [m/s].

    Parameters default to ``wheel_cfg`` (k, exit_angle_deg as beta / beta2,
    turgo_jet_angle_deg as alpha). ``blade_inlet_deg`` (Turgo only) adds incidence loss;
    None = blade matched to the flow.
    """
    t = _wheel_type(wheel_cfg, kind)
    k = k if k is not None else (wheel_cfg.k if wheel_cfg else 0.5)
    beta = beta_deg if beta_deg is not None else (wheel_cfg.exit_angle_deg if wheel_cfg else 15.0)
    U, c = float(U), float(c)
    if t == "pelton":
        alpha = 0.0
        c_u1, c_a1 = c, 0.0
        w_u1, w_a1 = c - U, 0.0
        w1 = abs(w_u1)
        beta1 = 0.0
        inc = 0.0
        kk = float(_eval_k(k, w1))
        w2 = kk * w1
        # exit: reversed (backwards) at beta from reversal, sideways component axial
        w_u2 = -np.sign(w_u1) * w2 * np.cos(np.radians(beta))
        w_a2 = w2 * np.sin(np.radians(beta))
    else:
        alpha = alpha_deg if alpha_deg is not None else (wheel_cfg.turgo_jet_angle_deg if wheel_cfg else 20.0)
        a = np.radians(alpha)
        c_u1, c_a1 = c * np.cos(a), c * np.sin(a)
        w_u1, w_a1 = c_u1 - U, c_a1
        w1 = float(np.hypot(w_u1, w_a1))
        beta1 = float(np.degrees(np.arctan2(w_a1, w_u1)))
        inc = 0.0 if blade_inlet_deg is None else beta1 - blade_inlet_deg
        kk = float(_eval_k(k, w1)) * float(incidence_factor(beta1, blade_inlet_deg))
        w2 = kk * w1
        w_u2 = -w2 * np.cos(np.radians(beta))
        w_a2 = w2 * np.sin(np.radians(beta))
    c_u2 = U + w_u2
    c_a2 = w_a2
    c2 = float(np.hypot(c_u2, c_a2))
    cap = float(_eval_capture(capture, U / c if c > 0 else 0.0))
    dcu = c_u1 - c_u2
    eta = 2.0 * U * dcu / c**2 * cap if c > 0 else 0.0
    return VelocityTriangle(
        type=t, U=U, c=c, alpha_deg=float(alpha), c_u1=float(c_u1), c_a1=float(c_a1),
        w_u1=float(w_u1), w_a1=float(w_a1), w1=float(w1), beta1_deg=float(beta1),
        blade_inlet_deg=blade_inlet_deg if t == "turgo" else None, incidence_deg=float(inc),
        k=kk, w2=float(w2), beta2_deg=float(beta), w_u2=float(w_u2), w_a2=float(w_a2),
        c_u2=float(c_u2), c_a2=float(c_a2), c2=c2,
        exit_abs_angle_deg=float(np.degrees(np.arctan2(c_a2, c_u2))),
        delta_cu=float(dcu), delta_ca=float(c_a1 - c_a2), capture=cap, efficiency=float(eta),
        exhaust_ke_fraction=c2**2 / c**2 if c > 0 else 0.0,
    )


# ---- core: change in tangential velocity (vectorised) -------------------------

def _delta_cu(U, c, t: str, k: KLike, beta: float, alpha: float, blade_inlet_deg, capture):
    """(c_u1 - c_u2) * capture [m/s] and (c_a1 - c_a2) [m/s]; arrays allowed."""
    U = np.asarray(U, dtype=float)
    c = np.asarray(c, dtype=float)
    b = np.radians(beta)
    with np.errstate(divide="ignore", invalid="ignore"):
        x = np.where(c > 0, U / np.where(c > 0, c, 1.0), 0.0)
    cap = _eval_capture(capture, x)
    if t == "pelton":
        w1 = c - U
        kk = _eval_k(k, w1)
        dcu = w1 * (1.0 + kk * np.cos(b))
        dca = np.zeros_like(dcu)  # symmetric split: the two halves' axial momenta cancel
    else:
        a = np.radians(alpha)
        wu, wa = c * np.cos(a) - U, c * np.sin(a)
        w1 = np.hypot(wu, wa)
        beta1 = np.degrees(np.arctan2(wa, wu))
        kk = _eval_k(k, w1) * incidence_factor(beta1, blade_inlet_deg)
        dcu = wu + kk * w1 * np.cos(b)
        dca = wa - kk * w1 * np.sin(b)
    return dcu * cap, dca * cap


def _params(wheel_cfg: WheelConfig | None, kw: dict):
    t = _wheel_type(wheel_cfg, kw.get("kind"))
    k = kw.get("k") if kw.get("k") is not None else (wheel_cfg.k if wheel_cfg else 0.5)
    beta = kw.get("beta_deg") if kw.get("beta_deg") is not None else (
        wheel_cfg.exit_angle_deg if wheel_cfg else 15.0)
    alpha = kw.get("alpha_deg") if kw.get("alpha_deg") is not None else (
        wheel_cfg.turgo_jet_angle_deg if wheel_cfg else 20.0)
    bi = kw.get("blade_inlet_deg") if "blade_inlet_deg" in kw else (
        getattr(wheel_cfg, "turgo_blade_inlet_deg", None) if wheel_cfg else None)
    return t, k, beta, alpha, bi, kw.get("capture")


_KW_DOC = """Keyword overrides: kind ('pelton'/'turgo'), k (float or k(w1)), beta_deg,
    alpha_deg (Turgo jet angle), blade_inlet_deg (Turgo incidence; None = matched),
    capture (lost-jet multiplier, float or capture(U/c)), radius [m] (default pitch_d/2)."""


# ---- public simulator interface -----------------------------------------------

def wheel_torque(omega, mdot, c, wheel_cfg: WheelConfig, **kw) -> float:
    """Jet torque on the wheel shaft [N m] at wheel speed omega [rad/s].

    mdot [kg/s] jet mass flow, c [m/s] jet speed at the wheel.
    T = mdot (c_u1 - c_u2) r * capture. Negative above runaway (jet brakes the wheel).
    """
    r = kw.get("radius", wheel_cfg.pitch_d / 2.0)
    t, k, beta, alpha, bi, cap = _params(wheel_cfg, kw)
    dcu, _ = _delta_cu(omega * r, c, t, k, beta, alpha, bi, cap)
    out = mdot * dcu * r
    return float(out) if np.ndim(out) == 0 else out


wheel_torque.__doc__ += "\n    " + _KW_DOC


def wheel_power(omega, mdot, c, wheel_cfg: WheelConfig, **kw) -> float:
    """Shaft power delivered by the jet [W] = wheel_torque * omega."""
    return wheel_torque(omega, mdot, c, wheel_cfg, **kw) * omega


def axial_thrust(omega, mdot, c, wheel_cfg: WheelConfig, **kw) -> float:
    """Axial force on the wheel [N] from the axial momentum change, mdot (c_a1 - c_a2).

    Zero for a centred Pelton (symmetric split; see geometry.splitter_offset_effect for the
    off-centre case). For a Turgo it is reduced from the inlet value mdot c sin(alpha)
    (~4.8 N at the start of the run, the design-notes figure) by the exhaust axial momentum.
    """
    r = kw.get("radius", wheel_cfg.pitch_d / 2.0)
    t, k, beta, alpha, bi, cap = _params(wheel_cfg, kw)
    _, dca = _delta_cu(omega * r, c, t, k, beta, alpha, bi, cap)
    out = mdot * dca
    return float(out) if np.ndim(out) == 0 else out


def wheel_efficiency(U_over_c, wheel_cfg: WheelConfig | None = None, *, c: float = 466.0, **kw):
    """Jet-to-shaft (hydraulic) efficiency [-] at blade-speed ratio U/c.

    Pelton: eta = 2 (U/c)(1 - U/c)(1 + k cos beta) (design notes / NPTEL ch. 7.5).
    Turgo:  eta = 2 (U/c)(c_u1 - c_u2)/c.
    c [m/s] is only needed when k or capture depend on the absolute speed.
    """
    t, k, beta, alpha, bi, cap = _params(wheel_cfg, kw)
    x = np.asarray(U_over_c, dtype=float)
    dcu, _ = _delta_cu(x * c, c, t, k, beta, alpha, bi, cap)
    out = 2.0 * x * dcu / c
    return float(out) if np.ndim(out) == 0 else out


wheel_efficiency.__doc__ += "\n    " + _KW_DOC


def optimal_speed(c: float, wheel_cfg: WheelConfig, **kw) -> tuple[float, float]:
    """Blade speed at peak efficiency: returns (U_opt [m/s], eta_max [-]).

    Pelton with constant k and no lost jet: U = c/2. Turgo: numerically ~0.45-0.47 c.
    Shaft speed is U / r.
    """
    res = minimize_scalar(lambda x: -wheel_efficiency(x, wheel_cfg, c=c, **kw),
                          bounds=(0.0, 1.0), method="bounded", options={"xatol": 1e-6})
    return float(res.x * c), float(-res.fun)


def runaway_speed(c: float, wheel_cfg: WheelConfig, **kw) -> float:
    """Zero-torque blade speed U [m/s] at the pitch radius (no external losses).

    Pelton: U = c exactly. Turgo: where c_u1 - c_u2 = 0; above U = c cos(alpha) the jet
    meets the blade backs and incidence loss dominates. With windage/bearings (losses.py)
    the real runaway is lower (design notes estimate ~0.8 c ~ 370 m/s), still far beyond
    a printed wheel's burst speed: plan containment for this.

    For a Turgo pass ``blade_inlet_deg``: with None (blade always matched to the flow) the
    model has no incidence loss and runaway comes out unphysically above c (~1.13 c).
    """
    t, k, beta, alpha, bi, cap = _params(wheel_cfg, kw)

    def f(U):
        return float(_delta_cu(U, c, t, k, beta, alpha, bi, None)[0])

    lo, hi = 1e-6 * c, 0.999999 * c
    while f(hi) > 0 and hi < 3 * c:
        hi *= 1.2
    if f(lo) <= 0:
        return 0.0
    if f(hi) > 0:
        return float(hi)
    return float(brentq(f, lo, hi, xtol=1e-9 * c))


# ---- Turgo blade-angle compromise ---------------------------------------------

def turgo_incidence_loss(blade_inlet_deg: float, U, c, alpha_deg: float = 20.0):
    """Specific incidence (shock) loss [J/kg] = 0.5 w1^2 sin^2(beta1 - beta_b) (cos^2 model)."""
    U, c = np.asarray(U, float), np.asarray(c, float)
    a = np.radians(alpha_deg)
    w1 = np.hypot(c * np.cos(a) - U, c * np.sin(a))
    b1 = turgo_inlet_angle(U, c, alpha_deg)
    d = np.radians(b1 - blade_inlet_deg)
    return 0.5 * w1**2 * np.where(np.abs(d) < np.pi / 2, np.sin(d) ** 2, 1.0)


def compromise_turgo_inlet_angle(
    U_series: Sequence[float],
    c_series: Sequence[float],
    weights: Sequence[float] | None = None,
    alpha_deg: float = 20.0,
) -> float:
    """Blade inlet angle [deg] minimising the weighted incidence loss over a run.

    Minimises sum_i weight_i * 0.5 w1_i^2 sin^2(beta1_i - beta_b). Weights can be time
    steps, mass flow * dt (energy weighting) or power; None = equal weights. Because the
    loss is ~quadratic in the angle error, the result is close to the weighted mean of
    beta1 (biased toward high-w1 points).
    """
    U = np.asarray(U_series, float)
    c = np.asarray(c_series, float)
    w = np.ones_like(U) if weights is None else np.asarray(weights, float)
    b1 = turgo_inlet_angle(U, c, alpha_deg)
    lo, hi = float(np.min(b1)) - 1.0, float(np.max(b1)) + 1.0
    res = minimize_scalar(lambda bb: float(np.sum(w * turgo_incidence_loss(bb, U, c, alpha_deg))),
                          bounds=(lo, hi), method="bounded", options={"xatol": 1e-6})
    return float(res.x)


# ---- plotting -----------------------------------------------------------------

def plot_velocity_triangles(tri: VelocityTriangle, ax=None):
    """Draw inlet and outlet triangles (u horizontal = blade motion, a vertical). Returns ax."""
    import matplotlib.pyplot as plt

    if ax is None:
        _, ax = plt.subplots(figsize=(6, 4))

    def arrow(x0, y0, dx, dy, color, label):
        ax.annotate("", xy=(x0 + dx, y0 + dy), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle="->", color=color, lw=1.8))
        ax.plot([], [], color=color, label=label)

    # inlet: c1 = U + w1, drawn from origin
    arrow(0, 0, tri.c_u1, tri.c_a1, "C0", f"c1 {tri.c:.0f} m/s")
    arrow(0, 0, tri.U, 0, "C2", f"U {tri.U:.0f} m/s")
    arrow(tri.U, 0, tri.w_u1, tri.w_a1, "C1", f"w1 {tri.w1:.0f} m/s, b1 {tri.beta1_deg:.1f} deg")
    # outlet, drawn below the inlet
    y0 = -0.15 * tri.c
    arrow(0, y0, tri.U, 0, "C2", "U (exit)")
    arrow(tri.U, y0, tri.w_u2, -tri.w_a2, "C3", f"w2 {tri.w2:.0f} m/s, b2 {tri.beta2_deg:.0f} deg")
    arrow(0, y0, tri.c_u2, -tri.c_a2, "C4", f"c2 {tri.c2:.0f} m/s")
    ax.set_aspect("equal")
    ax.set_xlabel("tangential u [m/s]")
    ax.set_ylabel("axial a [m/s]")
    ax.set_title(f"{tri.type} triangles, U/c = {tri.U / tri.c:.2f}, eta = {tri.efficiency:.3f}")
    ax.legend(fontsize=7, loc="best")
    ax.autoscale()
    return ax


# ---- demo ---------------------------------------------------------------------

if __name__ == "__main__":
    from dataclasses import replace

    from .config import load_config
    from .gas import rad_s_to_rpm

    cfg = load_config()
    c = 466.0
    mdot = 0.030
    bb = compromise_turgo_inlet_angle([100, 60, 33], [466, 466, 466], weights=[1400, 490, 150])
    for D in (0.200, 0.250):
        for typ in ("pelton", "turgo"):
            w = replace(cfg.wheel, type=typ, pitch_d=D)
            kw = {"blade_inlet_deg": bb} if typ == "turgo" else {}
            Uo, eo = optimal_speed(c, w, **kw)
            Ur = runaway_speed(c, w, **kw)
            print(f"\n{typ} D = {D * 1e3:.0f} mm, c = {c:.0f} m/s, mdot = {mdot} kg/s: "
                  f"U_opt {Uo:.0f} m/s ({rad_s_to_rpm(Uo / (D / 2)):.0f} rpm) eta_max {eo:.3f}; "
                  f"runaway U {Ur:.0f} m/s ({rad_s_to_rpm(Ur / (D / 2)):.0f} rpm)"
                  + (f"; blade inlet {bb:.1f} deg (power-weighted compromise)" if kw else ""))
            print(f"{'rpm':>7} {'U':>6} {'U/c':>5} {'beta1':>6} {'eta':>6} {'T Nm':>6} {'P W':>7} {'Fax N':>6}")
            for rpm in (3000, 6000, 9600, 15000, 25000):
                om = rpm * np.pi / 30
                U = om * D / 2
                tri = velocity_triangle(U, c, w, **kw)
                print(f"{rpm:7.0f} {U:6.1f} {U / c:5.2f} {tri.beta1_deg:6.1f} {tri.efficiency:6.3f} "
                      f"{wheel_torque(om, mdot, c, w, **kw):6.2f} {wheel_power(om, mdot, c, w, **kw):7.0f} "
                      f"{axial_thrust(om, mdot, c, w, **kw):6.2f}")
    print("\nTurgo beta1 check (c=466, a=20):",
          [round(float(turgo_inlet_angle(U, 466.0)), 1) for U in (100, 60, 33)])
    print(f"Power-weighted compromise Turgo blade inlet angle: {bb:.1f} deg")
