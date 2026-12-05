"""Loss models in and around the impulse wheel.

Two kinds of loss are kept apart because a simulator treats them differently:

* Parasitic shaft losses (disc windage, bucket windage, exhaust re-entrainment, bearings,
  Turgo thrust washer, belt, seal). These are torques on the wheel shaft that a
  time-domain simulator subtracts from the bucket torque given by `hackallax.wheel`.
* Flow losses (jet entrainment over the standoff, misalignment, jet slipping past buckets,
  bucket friction through k, leaving loss). Bucket friction and the leaving loss are already
  inside the ideal bucket formula eta = 2 (U/c)(1 - U/c)(1 + k cos beta), so they appear only
  in the energy budget. The three jet-approach losses are not in that formula and are offered
  as torques too (`include_jet=True`).

Generator-side losses (winding, brush, iron, no-load torque) belong to the electronics side
and are excluded.

Everything is SI: m, kg, s, Pa abs, K, rad/s, N m, W.

Main entry points
-----------------
`LossModel`            dataclass bundle of geometry, bearing, belt and housing options.
`loss_breakdown(omega, model, mdot, c, ...)`   dict of parasitic (and jet) losses in W.
`total_loss_torque(omega, model, ...)`         summed loss torque in N m.
`loss_budget(cfg, omega, mdot, c, ...)`        full budget incl. flow losses, % of jet power.
`rank_mitigations(cfg, points, model)`         design changes ranked by run-average watts saved.

Run ``python3 -m hackallax.losses`` for the baseline budget.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from . import gas

# --------------------------------------------------------------------------------------
# 1. Disc windage (Daily & Nece 1960, von Karman / Cochran free disc)
# --------------------------------------------------------------------------------------
# Convention used throughout (Schlichting, Daily & Nece): the TOTAL moment on both faces of
# the disc is  M = 0.5 * Cm * rho * omega^2 * r^5,  Re = omega r^2 / nu,  G = s / r.
# Check of the convention: regime I is Couette flow in both gaps, per face
# M_face = pi mu omega r^4 / (2 s), so M_total = pi mu omega r^4 / s which gives
# Cm = 2 pi / (G Re), exactly Daily & Nece's regime I constant. The free-disc constants 3.87
# (Cochran laminar, G'(0) = -0.616) and 0.146 (von Karman 1/7 power law) are both-face values
# in the same convention. Per face, halve the moment.
#
# Daily, J.W. & Nece, R.E. (1960) "Chamber dimension effects on induced flow and frictional
# resistance of enclosed rotating disks", ASME J. Basic Eng. 82, 217-232.
#   I   laminar, merged boundary layers      Cm = 2 pi / (G Re)
#   II  laminar, separate boundary layers    Cm = 3.70 G^0.1 / Re^0.5
#   III turbulent, merged boundary layers    Cm = 0.080 / (G^(1/6) Re^0.25)
#   IV  turbulent, separate boundary layers  Cm = 0.102 G^0.1 / Re^0.2
# Their tests covered G = 0.0127 .. 0.217 and Re = 1e3 .. 1e7, sealed casing, no throughflow.
# Regime selection: the governing regime is the one with the largest Cm (the curves cross at
# the regime boundaries on Daily & Nece's chart), which also keeps Cm continuous.

DN_CONSTANTS = {"I": 2.0 * math.pi, "II": 3.70, "III": 0.080, "IV": 0.102}
FREE_DISC_LAMINAR = 3.87   # Cm = 3.87 Re^-0.5, both faces (Cochran 1934 / Schlichting)
FREE_DISC_TURBULENT = 0.146  # Cm = 0.146 Re^-0.2, both faces (von Karman 1921 / Schlichting)


def air_props(T: float = gas.T_STD, p: float = gas.P_ATM) -> tuple[float, float, float]:
    """Return (rho [kg/m3], mu [Pa s], nu [m2/s]) of air at T [K], p [Pa]."""
    rho = gas.density(p, T)
    mu = gas.air_viscosity(T)
    return rho, mu, mu / rho


def disc_reynolds(omega: float, r: float, nu: float) -> float:
    """Rotational Reynolds number Re = omega r^2 / nu [-]."""
    return abs(omega) * r * r / nu


def cm_enclosed(Re: float, G: float) -> tuple[float, str]:
    """Daily & Nece enclosed-disc moment coefficient (both faces) and the regime label."""
    Re = max(Re, 1.0)
    cands = {
        "I": DN_CONSTANTS["I"] / (G * Re),
        "II": DN_CONSTANTS["II"] * G**0.1 / Re**0.5,
        "III": DN_CONSTANTS["III"] / (G ** (1.0 / 6.0) * Re**0.25),
        "IV": DN_CONSTANTS["IV"] * G**0.1 / Re**0.2,
    }
    regime = max(cands, key=cands.get)
    return cands[regime], regime


def cm_free(Re: float) -> tuple[float, str]:
    """Free disc in still air, both faces. Max of laminar and turbulent (continuous).

    The max switches to turbulent at Re ~ 5.5e4, earlier than the physical transition
    (~2-3e5), so it is slightly conservative in between. The wheel runs at Re ~ 1e5-6e5.
    """
    Re = max(Re, 1.0)
    lam = FREE_DISC_LAMINAR / Re**0.5
    turb = FREE_DISC_TURBULENT / Re**0.2
    return (lam, "free-laminar") if lam >= turb else (turb, "free-turbulent")


def disc_windage(omega: float, r: float, gap: float | None = None,
                 T: float = gas.T_STD, p: float = gas.P_ATM) -> dict:
    """Friction moment of a plain disc of radius r [m] spinning at omega [rad/s].

    gap: axial clearance s [m] to the housing wall on each side, None for a free disc.
    Returns dict with torque [N m] (both faces), power [W], Cm, Re, G, regime.
    """
    rho, _, nu = air_props(T, p)
    Re = disc_reynolds(omega, r, nu)
    if gap is None:
        Cm, regime = cm_free(Re)
        G = math.inf
    else:
        G = gap / r
        Cm, regime = cm_enclosed(Re, G)
    M = 0.5 * Cm * rho * omega**2 * r**5
    return {"torque": M, "power": M * abs(omega), "Cm": Cm, "Re": Re, "G": G, "regime": regime}


# --------------------------------------------------------------------------------------
# 2. Bucket windage (engineering estimate)
# --------------------------------------------------------------------------------------
# P = n_idle * 0.5 * rho * Cd_eff * A_f * U^3 * shroud_factor,  A_f = width * radial length.
# Cd_eff is an EFFECTIVE drag coefficient per bucket at pitch speed. An isolated cup has
# Cd ~ 0.4 (convex side leading) to 1.4 (open side leading), but in a ring at pitch/height
# ~1.3 each bucket sits in the wake of the one ahead and the air in the bucket annulus is
# dragged round with the wheel, so Cd_eff is much lower. Values below give hydro-scale Pelton
# ventilation losses of roughly 0.1-0.4 % of rated power, which is the range usually quoted
# for large machines; for this small, fast air wheel they give hundreds of watts at start.
# Treat the result as +-2x. Measure it with a spin-down test (see docs).
BUCKET_CD = {"low": 0.04, "nominal": 0.10, "high": 0.25}
# A stationary close-fitting shroud around the bucket path (jet entry and exhaust ports
# left open) cuts the radial "fan" throughflow. Factor on bucket windage, typical 0.3-0.7.
SHROUD_FACTOR = 0.5


def bucket_windage(omega: float, r_pitch: float, n_buckets: int, width: float, radial: float,
                   cd: float | str = "nominal", shroud: bool = False, active_buckets: float = 1.5,
                   T: float = gas.T_STD, p: float = gas.P_ATM,
                   shroud_factor: float = SHROUD_FACTOR) -> dict:
    """Form drag and pumping of the idle buckets. Scales with n, A_f, rho and U^3.

    Partial admission: only `active_buckets` of n are in the jet at any time; the rest pump
    air, so they are counted as idle. Returns torque [N m], power [W], U [m/s], Cd.
    """
    cd_val = BUCKET_CD[cd] if isinstance(cd, str) else float(cd)
    rho = gas.density(p, T)
    U = abs(omega) * r_pitch
    n_idle = max(n_buckets - active_buckets, 0.0)
    P = n_idle * 0.5 * rho * cd_val * width * radial * U**3
    if shroud:
        P *= shroud_factor
    tq = P / abs(omega) if omega else 0.0
    return {"torque": tq, "power": P, "U": U, "Cd": cd_val}


# --------------------------------------------------------------------------------------
# 3. Exhaust: re-entrainment and vent sizing
# --------------------------------------------------------------------------------------

def exit_velocity(c: float, U: float, k: float, beta_deg: float) -> tuple[float, float, float]:
    """Absolute velocity leaving a Pelton bucket.

    Relative exit speed w2 = k (c - U) at beta from full reversal. Components:
    tangential c2u = U - w2 cos(beta) (positive = with the wheel), sideways c2s = w2 sin(beta).
    Returns (c2 magnitude, c2u, c2s) in m/s.
    """
    w2 = k * max(c - U, 0.0)
    b = math.radians(beta_deg)
    c2u = U - w2 * math.cos(b)
    c2s = w2 * math.sin(b)
    return math.hypot(c2u, c2s), c2u, c2s


def reentrainment(omega: float, r_pitch: float, mdot: float, c: float, k: float, beta_deg: float,
                  fraction: float) -> dict:
    """Drag from exhaust that bounces off the housing back into the bucket path.

    A fraction f of the exhaust mass flow comes back and hits the wheel head on with its exit
    speed c2 and is then carried away at U, so F = f mdot (c2 + U). f is a user estimate:
    ~0.01 well vented, 0.05 typical tight housing, 0.1-0.3 tight housing with poor drains.
    """
    U = abs(omega) * r_pitch
    c2, _, _ = exit_velocity(c, U, k, beta_deg)
    F = fraction * mdot * (c2 + U)
    return {"torque": F * r_pitch, "power": F * U, "force": F}


def exhaust_vent_area(mdot: float, T: float = 250.0, v_target: float = 15.0,
                      entrained_multiplier: float = 2.5, p: float = gas.P_ATM) -> float:
    """Housing vent area [m2] so the exhaust leaves at about v_target [m/s].

    The jet mass flow is joined by air the wheel pumps and the jet entrains; the multiplier
    (2-3) covers that. Exhaust is cold (static ~180-250 K) so it is denser than room air.
    """
    rho = gas.density(p, T)
    return entrained_multiplier * mdot / (rho * v_target)


# --------------------------------------------------------------------------------------
# 4. Jet losses before the bucket
# --------------------------------------------------------------------------------------

def jet_static_temperature(c: float, T0: float) -> float:
    """Static temperature of the jet [K]: T = T0 - c^2 / (2 cp) (adiabatic, any efficiency)."""
    return max(T0 - c * c / (2.0 * gas.CP), 50.0)


def potential_core_length(M_jet: float) -> float:
    """Approximate potential core length x_c/d of a round jet [-].

    Incompressible jets: ~4-6 d. Supersonic jets are longer; a common empirical fit is
    x_c/d ~ 4.2 + 1.1 M^2. Approximate, +-30 %.
    """
    return 4.2 + 1.1 * M_jet**2


def jet_entrainment(x_over_d: float, c: float, T0: float, T_amb: float = gas.T_STD,
                    coeff: float = 0.08) -> dict:
    """Mass entrained by the free jet over the standoff, as a fraction e of the jet flow.

    e = coeff * (x/d) * sqrt(rho_amb / rho_jet) * phi(Mc)
    coeff ~0.08 per diameter in the near field (Ricou & Spalding give 0.32 far downstream;
    the near field entrains less). phi is the compressible shear-layer growth reduction,
    phi = 0.23 + 0.77 exp(-3 Mc^2) (curve fit to the "Langley" experimental trend), with the
    convective Mach Mc = c / (a_jet + a_amb). Momentum flux is conserved so the mean velocity
    drops to c/(1+e); centreline velocity is unchanged inside the potential core.
    """
    Tj = jet_static_temperature(c, T0)
    a_j = math.sqrt(gas.GAMMA * gas.R_AIR * Tj)
    a_a = math.sqrt(gas.GAMMA * gas.R_AIR * T_amb)
    Mj = c / a_j
    Mc = c / (a_j + a_a)
    phi = 0.23 + 0.77 * math.exp(-3.0 * Mc * Mc)
    e = coeff * x_over_d * math.sqrt(Tj / T_amb) * phi   # rho_amb/rho_jet = Tj/T_amb at equal p
    xc = potential_core_length(Mj)
    cl = 1.0 if x_over_d <= xc else xc / x_over_d
    return {"e": e, "mean_velocity_ratio": 1.0 / (1.0 + e), "centreline_ratio": cl,
            "core_length_d": xc, "M_jet": Mj, "Mc": Mc}


def bucket_work(mdot: float, c: float, U: float, k: float, beta_deg: float) -> float:
    """Ideal bucket power [W]: mdot U (c - U)(1 + k cos beta). Matches the design-notes eta."""
    return mdot * U * max(c - U, 0.0) * (1.0 + k * math.cos(math.radians(beta_deg)))


def jet_losses(U: float, mdot: float, c: float, k: float, beta_deg: float, T0: float,
               standoff: float, jet_d: float, lateral_offset: float = 0.0,
               angle_deg: float = 0.0, miss_fraction: float = 0.0,
               entrain_coeff: float = 0.08, T_amb: float = gas.T_STD) -> dict:
    """Jet-approach losses in W (each a reduction of the ideal bucket work).

    entrainment: entrained air enters the bucket and must be accelerated:
        dP = mdot e U^2 (1 + k cos beta)
    misalignment: in-plane angle error -> effective jet speed c cos(theta); lateral offset of
        the jet from the splitter -> uneven split and spill, loss ~ 2 (offset/d)^2 of the
        bucket work (rough: 0.1 d offset ~ 2 %, 0.25 d ~ 12 %).
    miss: the share of the jet that slips between buckets or hits the back of the incoming
        bucket (from hackallax.geometry); treated as doing no work.
    """
    if mdot <= 0 or c <= 0:
        return {"jet entrainment": 0.0, "jet misalignment": 0.0, "jet miss/slip": 0.0}
    kb = 1.0 + k * math.cos(math.radians(beta_deg))
    ent = jet_entrainment(standoff / jet_d, c, T0, T_amb, entrain_coeff)
    p_ent = mdot * ent["e"] * U * U * kb if c > U else 0.0
    P0 = bucket_work(mdot, c, U, k, beta_deg)
    P_ang = bucket_work(mdot, c * math.cos(math.radians(angle_deg)), U, k, beta_deg)
    p_mis = (P0 - P_ang) + min(2.0 * (lateral_offset / jet_d) ** 2, 1.0) * P_ang
    p_miss = miss_fraction * P0
    return {"jet entrainment": p_ent, "jet misalignment": p_mis, "jet miss/slip": p_miss}


# --------------------------------------------------------------------------------------
# 5. Bucket k: roughness and compressibility (parametric estimate)
# --------------------------------------------------------------------------------------
# Equivalent sand-grain roughness ks [m] for finishes (typical, not measured).
ROUGHNESS = {
    "fdm_0.2mm_layers": 0.15e-3,   # layer lines across the flow, peak-valley ~ layer height
    "fdm_0.1mm_layers": 0.08e-3,
    "sls_pa12": 0.04e-3,           # Ra ~ 6-12 um as printed
    "sanded_or_vapour_smoothed": 0.010e-3,
    "coated_polished": 0.002e-3,   # epoxy / clear coat, polished; machined Al similar
}


def relative_mach(c: float, U: float, T0: float) -> float:
    """Mach number of the flow relative to the bucket, (c - U) / a_static [-]."""
    a = math.sqrt(gas.GAMMA * gas.R_AIR * jet_static_temperature(c, T0))
    return max(c - U, 0.0) / a


def normal_shock_k(M: float) -> float:
    """Velocity retention after a normal shock and re-expansion to ambient [-].

    Upper-bound loss: a real splitter makes an oblique / detached shock system that loses less.
    """
    if M <= 1.0:
        return 1.0
    g = gas.GAMMA
    pr_t = ((g + 1) * M * M / ((g - 1) * M * M + 2)) ** (g / (g - 1)) * \
        ((g + 1) / (2 * g * M * M - (g - 1))) ** (1 / (g - 1))      # p02/p01
    p01_p = (1 + 0.5 * (g - 1) * M * M) ** (g / (g - 1))
    e = (g - 1) / g
    num = 1.0 - (1.0 / (p01_p * pr_t)) ** e
    den = 1.0 - (1.0 / p01_p) ** e
    return math.sqrt(max(num / den, 0.0))


def bucket_k(ks: float, c: float, U: float, T0: float, jet_d: float = 6e-3,
             bucket_width: float = 27e-3, bucket_radial: float = 16e-3, beta_deg: float = 15.0,
             k_other: float = 0.65, p: float = gas.P_ATM) -> dict:
    """Parametric relative-velocity retention k = k_other * k_friction * k_shock.

    k_friction: the jet spreads into a sheet of thickness h = pi d^2 / (8 L_r) on each half
        of the bucket and runs a path L ~ (pi - beta) * width / 4. Wall friction gives
        w_out / w_in = exp(-cf L / (2 h)), cf = f_Darcy / 4 from Haaland with hydraulic
        diameter 4h, so roughness counts relative to the sheet thickness (~0.9 mm here).
    k_shock: normal-shock bound at the relative Mach (see `normal_shock_k`).
    k_other: mixing of the air sheet with the surrounding air (an air jet in air has no free
        surface, unlike water), spill over the lip and secondary flows. 0.65 is chosen so a
        0.2 mm-layer FDM bucket lands near the design-notes guess k ~ 0.5. Range 0.55-0.8.
    """
    w = max(c - U, 1.0)
    Ts = jet_static_temperature(c, T0)
    rho = gas.density(p, Ts)
    nu = gas.air_viscosity(Ts) / rho
    h = math.pi * jet_d**2 / (8.0 * bucket_radial)
    L = (math.pi - math.radians(beta_deg)) * bucket_width / 4.0
    Dh = 4.0 * h
    Re = w * Dh / nu
    rel = ks / Dh
    inv_sqrt_f = -1.8 * math.log10(6.9 / Re + (rel / 3.7) ** 1.11)
    cf = 1.0 / inv_sqrt_f**2 / 4.0
    k_fr = math.exp(-cf * L / (2.0 * h))
    M = relative_mach(c, U, T0)
    k_sh = normal_shock_k(M)
    return {"k": k_other * k_fr * k_sh, "k_friction": k_fr, "k_shock": k_sh, "cf": cf,
            "sheet_h": h, "path_L": L, "M_rel": M}


# --------------------------------------------------------------------------------------
# 7. Bearings
# --------------------------------------------------------------------------------------
# Typical mineral oils, viscosity index ~100: kinematic viscosity [cSt] at 40 C and 100 C.
# ISO VG 5 is a spindle oil (sewing machine / "light machine oil" is often VG 10-22).
OIL_GRADES = {"VG5": (5.0, 1.7), "VG10": (10.0, 2.6), "VG22": (22.0, 4.3), "VG32": (32.0, 5.4)}


def oil_viscosity(grade: str, T_C: float) -> tuple[float, float]:
    """(mu [Pa s], nu [cSt]) of an ISO VG oil at T_C [C], Walther / ASTM D341 interpolation.

    log10 log10(nu + 0.7) = A - B log10(T_K), fitted through the 40 C and 100 C values.
    Density ~ 870 - 0.63 (T_C - 15) kg/m3.
    """
    n40, n100 = OIL_GRADES[grade]
    t1, t2 = math.log10(313.15), math.log10(373.15)
    y1, y2 = math.log10(math.log10(n40 + 0.7)), math.log10(math.log10(n100 + 0.7))
    B = (y1 - y2) / (t2 - t1)
    A = y1 + B * t1
    nu = 10 ** (10 ** (A - B * math.log10(T_C + 273.15))) - 0.7
    rho = 870.0 - 0.63 * (T_C - 15.0)
    return nu * 1e-6 * rho, nu


def petroff_torque(mu: float, R: float, L: float, c_radial: float, omega: float) -> float:
    """Petroff friction torque of a concentric journal [N m]: T = 2 pi mu R^3 L omega / c_r."""
    return 2.0 * math.pi * mu * R**3 * L * abs(omega) / c_radial


def sommerfeld(mu: float, R: float, L: float, c_radial: float, omega: float, W: float) -> float:
    """Sommerfeld number S = (R/c)^2 mu N / P, N in rev/s, P = W / (2 R L) [-]."""
    if W <= 0:
        return math.inf
    N = abs(omega) / (2.0 * math.pi)
    return (R / c_radial) ** 2 * mu * N / (W / (2.0 * R * L))


# Raimondi & Boyd (1958), full journal, L/D = 1: (S, (R/c) f) pairs (as tabulated in Shigley).
_RB_S = np.array([0.00474, 0.0188, 0.0446, 0.121, 0.264, 0.631, 1.33])
_RB_PHI = np.array([0.514, 1.05, 1.70, 3.22, 5.79, 12.8, 26.4])


def rb_friction_variable(S: float) -> float:
    """(R/c) f from Raimondi & Boyd L/D = 1; Petroff asymptote 2 pi^2 S + 0.15 above S = 1.33."""
    if S >= _RB_S[-1]:
        return 2.0 * math.pi**2 * S + 0.15
    if S <= _RB_S[0]:
        return float(_RB_PHI[0] * (S / _RB_S[0]) ** 0.5)  # heavily loaded: rough extrapolation
    return float(np.exp(np.interp(np.log(S), np.log(_RB_S), np.log(_RB_PHI))))


def palmgren_torque(omega: float, dm: float, nu_cSt: float, P: float, C0: float,
                    f0: float = 1.5, f1_coeff: float = 0.0007) -> float:
    """Ball bearing friction torque [N m], Palmgren (older SKF catalogue form).

    M0 = 1e-7 f0 (nu n)^(2/3) dm^3 [N mm] for nu n >= 2000, else 160e-7 f0 dm^3
    M1 = f1 P dm [N mm], f1 = 0.0007 (P/C0)^0.5 for deep groove ball bearings.
    n in rpm, nu in cSt, dm in mm. f0 ~ 0.7-2 for deep groove ball (grease ~1.5, oil bath 2).
    Shields add nothing; contact seals (2RS) add roughly as much again; use shields (ZZ).
    """
    n = abs(omega) * 30.0 / math.pi
    dmm = dm * 1e3
    vn = nu_cSt * n
    M0 = 1e-7 * f0 * vn ** (2.0 / 3.0) * dmm**3 if vn >= 2000 else 160e-7 * f0 * dmm**3
    M1 = f1_coeff * math.sqrt(max(P, 0.0) / C0) * P * dmm
    return (M0 + M1) * 1e-3


@dataclass
class BearingSpec:
    """Wheel-shaft bearings. kind = "bushing" (oiled bronze) or "ball"."""
    kind: str = "bushing"
    count: int = 2
    shaft_d: float = 8e-3          # m
    length: float = 14e-3          # m, bushing length
    diametral_clearance: float = 16e-6  # m
    oil: str = "VG22"
    oil_T_C: float = 30.0          # C, film temperature
    radial_load: float = 60.0      # N total (wheel weight + belt pull); jet force added on top
    # ball option (608-2Z: 8 x 22 x 7 mm, C0 ~ 1.37 kN)
    ball_dm: float = 15e-3
    ball_C0: float = 1370.0
    ball_f0: float = 1.5
    ball_grease_nu: float = 100.0  # cSt base oil
    # Turgo thrust washer
    thrust_mu: float = 0.10        # oiled bronze or PTFE on steel ~0.05-0.15
    thrust_r_mean: float = 6e-3    # m


def bearing_torque(omega: float, spec: BearingSpec, extra_radial: float = 0.0) -> dict:
    """Total bearing friction torque [N m] for all journals plus diagnostic numbers."""
    W = (spec.radial_load + extra_radial) / spec.count
    if spec.kind == "ball":
        T1 = palmgren_torque(omega, spec.ball_dm, spec.ball_grease_nu, W, spec.ball_C0, spec.ball_f0)
        return {"torque": spec.count * T1, "S": math.nan, "petroff": math.nan}
    mu, _ = oil_viscosity(spec.oil, spec.oil_T_C)
    R = spec.shaft_d / 2.0
    cr = spec.diametral_clearance / 2.0
    tp = petroff_torque(mu, R, spec.length, cr, omega)
    S = sommerfeld(mu, R, spec.length, cr, omega, W)
    t_rb = (cr / R) * rb_friction_variable(S) * W * R if math.isfinite(S) else tp
    return {"torque": spec.count * max(tp, t_rb), "S": S, "petroff": spec.count * tp}


def thrust_washer_torque(axial_force: float, mu: float, r_mean: float) -> float:
    """Turgo thrust washer [N m]: T = mu F r_mean (dry or boundary lubrication)."""
    return mu * abs(axial_force) * r_mean


# --------------------------------------------------------------------------------------
# 8. Belt
# --------------------------------------------------------------------------------------
# Typical values (not manufacturer ratings): efficiency at rated load, max belt speed m/s,
# minimum pulley pitch diameter m. Efficiency falls at light load. Check the belt maker's
# power tables for the chosen section before building.
BELT_TYPES = {
    "timing_gt2_2mm": {"eff": 0.97, "v_max": 40.0, "d_min": 8e-3, "tooth": True},
    "timing_gt3_3mm": {"eff": 0.97, "v_max": 40.0, "d_min": 15e-3, "tooth": True},
    "timing_htd_5m": {"eff": 0.97, "v_max": 40.0, "d_min": 25e-3, "tooth": True},
    "poly_v_pj": {"eff": 0.96, "v_max": 50.0, "d_min": 20e-3, "tooth": False},
    "v_belt_classical": {"eff": 0.94, "v_max": 30.0, "d_min": 50e-3, "tooth": False},
    "flat_polyamide": {"eff": 0.98, "v_max": 60.0, "d_min": 25e-3, "tooth": False},
}


@dataclass
class BeltSpec:
    """Wheel-to-generator belt. ratio = wheel rpm / generator rpm, so the WHEEL pulley is small."""
    kind: str = "timing_gt3_3mm"
    wheel_pulley_d: float = 24e-3   # m pitch diameter (small pulley, on the wheel shaft)
    ratio: float = 4.0
    width: float = 9e-3             # m
    length: float = 0.45            # m
    efficiency: float | None = None  # override the table


def belt_speed(omega: float, wheel_pulley_d: float) -> float:
    """Belt speed [m/s] = omega * r of the wheel pulley."""
    return abs(omega) * wheel_pulley_d / 2.0


def belt_loss(omega: float, spec: BeltSpec, transmitted_power: float,
              T: float = gas.T_STD) -> dict:
    """Belt loss [W]: (1 - eta) P_transmitted + windage of the belt and pulleys.

    Windage: skin friction on both belt faces, cf ~ 0.005, plus x3 for timing belts to cover
    tooth air pumping in the mesh. It is a fraction of a watt at 10-20 m/s.
    """
    t = BELT_TYPES[spec.kind]
    eta = spec.efficiency if spec.efficiency is not None else t["eff"]
    v = belt_speed(omega, spec.wheel_pulley_d)
    rho = gas.density(gas.P_ATM, T)
    p_wind = 0.5 * rho * 0.005 * (2.0 * spec.length * spec.width) * v**3 * (3.0 if t["tooth"] else 1.0)
    p_load = (1.0 - eta) * max(transmitted_power, 0.0)
    return {"power": p_load + p_wind, "load": p_load, "windage": p_wind, "v": v,
            "v_max": t["v_max"], "over_speed": v > t["v_max"],
            "pulley_ok": spec.wheel_pulley_d >= t["d_min"]}


# --------------------------------------------------------------------------------------
# Model bundle and summing
# --------------------------------------------------------------------------------------

@dataclass
class LossGeometry:
    """Wheel, housing and jet geometry used by the loss models (SI)."""
    pitch_d: float = 0.200
    n_buckets: int = 30
    bucket_width: float = 27e-3
    bucket_radial: float = 16e-3
    bucket_depth: float = 6e-3
    disc_r: float | None = None      # plain-disc radius; default pitch_r - bucket_radial / 2
    housing_gap: float | None = 10e-3  # axial gap each side [m]; None = no housing (free disc)
    shroud: bool = False             # stationary close shroud around the bucket path
    jet_d: float = 6e-3
    standoff: float = 12e-3
    jet_lateral_offset: float = 0.3e-3   # jet centre vs splitter [m]
    jet_angle_deg: float = 0.0           # in-plane aiming error
    jet_miss_fraction: float = 0.03      # from hackallax.geometry
    bucket_ks: float = ROUGHNESS["fdm_0.2mm_layers"]

    @property
    def r_pitch(self) -> float:
        return self.pitch_d / 2.0

    @property
    def r_disc(self) -> float:
        return self.disc_r if self.disc_r is not None else self.r_pitch - self.bucket_radial / 2.0


@dataclass
class LossModel:
    """Everything needed to evaluate parasitic and jet losses at a wheel speed."""
    geom: LossGeometry = field(default_factory=LossGeometry)
    bearing: BearingSpec = field(default_factory=BearingSpec)
    belt: BeltSpec = field(default_factory=BeltSpec)
    k: float = 0.5                  # bucket k used for exhaust velocity and jet force
    beta_deg: float = 15.0
    wheel_type: str = "pelton"
    turgo_jet_angle_deg: float = 20.0
    housing_air_T: float = gas.T_STD  # K; cold exhaust lowers it, raising density
    p_amb: float = gas.P_ATM
    bucket_cd: float | str = "nominal"
    reentrain_fraction: float = 0.05
    seal_torque: float = 0.0        # N m; 0 for a clearance hole, ~0.02-0.05 for a lip seal
    entrain_coeff: float = 0.08
    T0_jet: float = gas.T_STD       # jet stagnation temperature for compressibility estimates
    drive_type: str = "belt"        # "belt" or "gears"
    gear_loss_fraction: float = 0.0  # mesh loss as a fraction of transmitted power (gears)

    @classmethod
    def from_config(cls, cfg, **overrides) -> "LossModel":
        """Build from a `hackallax.config.DesignConfig`; keyword overrides go to LossModel."""
        geom = LossGeometry(pitch_d=cfg.wheel.pitch_d, jet_d=cfg.nozzle.design_jet_d,
                            standoff=cfg.nozzle.standoff)
        m = cls(geom=geom, belt=BeltSpec(ratio=cfg.wheel.belt_ratio), k=cfg.wheel.k,
                beta_deg=cfg.wheel.exit_angle_deg, wheel_type=cfg.wheel.type,
                turgo_jet_angle_deg=cfg.wheel.turgo_jet_angle_deg, p_amb=cfg.run.p_ambient,
                T0_jet=cfg.tank.T0)
        drive = getattr(cfg, "drive", None)
        if drive is not None and drive.type == "gears":
            from .gears import from_toml
            pair = from_toml(vars(cfg.gears))
            m = replace(m, drive_type="gears", gear_loss_fraction=pair.mesh_loss_fraction())
        return replace(m, **overrides)


def jet_force(mdot: float, c: float, U: float, k: float, beta_deg: float) -> float:
    """Tangential bucket force [N] = mdot (c - U)(1 + k cos beta), loads the bearings."""
    return mdot * max(c - U, 0.0) * (1.0 + k * math.cos(math.radians(beta_deg)))


def loss_breakdown(omega: float, model: LossModel | None = None, mdot: float = 0.0, c: float = 0.0,
                   load_torque: float = 0.0, include_jet: bool = True) -> dict[str, float]:
    """Parasitic (and optionally jet-approach) losses in W at wheel speed omega [rad/s].

    mdot [kg/s], c [m/s]: jet; needed for re-entrainment, jet losses and bearing jet load.
    load_torque [N m]: generator torque reflected to the wheel shaft, sets the belt load.
    Bucket friction and leaving loss are NOT included (they are in the wheel.py torque).
    """
    m = model or LossModel()
    g = m.geom
    w = abs(omega)
    U = w * g.r_pitch
    T = m.housing_air_T
    out: dict[str, float] = {}
    out["disc windage"] = disc_windage(w, g.r_disc, g.housing_gap, T, m.p_amb)["power"]
    out["bucket windage"] = bucket_windage(w, g.r_pitch, g.n_buckets, g.bucket_width, g.bucket_radial,
                                           m.bucket_cd, g.shroud, T=T, p=m.p_amb)["power"]
    out["exhaust re-entrainment"] = reentrainment(w, g.r_pitch, mdot, c, m.k, m.beta_deg,
                                                  m.reentrain_fraction)["power"] if mdot > 0 else 0.0
    Fj = jet_force(mdot, c, U, m.k, m.beta_deg)
    out["bearings"] = bearing_torque(w, m.bearing, Fj)["torque"] * w
    if m.wheel_type == "turgo":
        Fa = mdot * c * math.sin(math.radians(m.turgo_jet_angle_deg))
        out["thrust washer"] = thrust_washer_torque(Fa, m.bearing.thrust_mu, m.bearing.thrust_r_mean) * w
    else:
        out["thrust washer"] = 0.0
    if m.drive_type == "gears":
        f = m.gear_loss_fraction
        out["belt"] = 0.0
        out["gear mesh"] = load_torque * w * f / (1.0 - f)
    else:
        out["belt"] = belt_loss(w, m.belt, load_torque * w, T)["power"]
        out["gear mesh"] = 0.0
    out["seal"] = m.seal_torque * w
    if include_jet:
        out.update(jet_losses(U, mdot, c, m.k, m.beta_deg, m.T0_jet, g.standoff, g.jet_d,
                              g.jet_lateral_offset, g.jet_angle_deg, g.jet_miss_fraction,
                              m.entrain_coeff, T))
    return out


def total_loss_torque(omega: float, model: LossModel | None = None, mdot: float = 0.0, c: float = 0.0,
                      load_torque: float = 0.0, include_jet: bool = True) -> float:
    """Sum of loss torques [N m] at omega, to subtract from the wheel.py bucket torque."""
    w = abs(omega)
    if w < 1e-6:
        w = 1e-6   # standstill: only bearing breakaway would matter, ignored here
    P = sum(loss_breakdown(w, model, mdot, c, load_torque, include_jet).values())
    return P / w


# --------------------------------------------------------------------------------------
# 10. Budget and mitigations
# --------------------------------------------------------------------------------------

# (time s, wheel rpm, mdot kg/s, jet c m/s, jet T0 K) from the design-notes predicted run.
# c at 15 s and 30 s from 70 % of ideal KE at the noted nozzle pressures with polytropic
# tank cooling (T0 = 293 (p/p0)^(0.25/1.25)).
BASELINE_POINTS = [
    (0.0, 9600.0, 0.030, 466.0, 293.0),
    (15.0, 5700.0, 0.019, 412.0, 265.0),
    (30.0, 3100.0, 0.013, 358.0, 242.0),
]

FLOW_KEYS = ["bucket friction (k)", "leaving loss", "jet entrainment", "jet misalignment", "jet miss/slip"]
SHAFT_KEYS = ["disc windage", "bucket windage", "exhaust re-entrainment", "bearings", "thrust washer",
              "belt", "gear mesh", "seal"]


def loss_budget(cfg=None, omega: float = 1000.0, mdot: float = 0.03, c: float = 466.0,
                geometry: LossGeometry | None = None, model: LossModel | None = None,
                T0: float | None = None) -> dict:
    """Full energy budget at one operating point.

    Jet power 0.5 mdot c^2 is split into bucket friction 0.5 mdot (1 - k^2)(c - U)^2,
    leaving loss 0.5 mdot c2^2, bucket work (these three sum exactly to the jet power), then the
    bucket work loses jet-approach and parasitic shaft losses; the belt carries the rest to
    the generator. Returns dict with 'losses' (W), 'pct' (% of jet power) and scalars.
    """
    if model is None:
        model = LossModel.from_config(cfg) if cfg is not None else LossModel()
    if geometry is not None:
        model = replace(model, geom=geometry)
    if T0 is not None:
        model = replace(model, T0_jet=T0)
    g = model.geom
    w = abs(omega)
    U = w * g.r_pitch
    P_jet = 0.5 * mdot * c * c
    c2, _, _ = exit_velocity(c, U, model.k, model.beta_deg)
    losses = {
        "bucket friction (k)": 0.5 * mdot * (1.0 - model.k**2) * max(c - U, 0.0) ** 2,
        "leaving loss": 0.5 * mdot * c2 * c2,
    }
    P_bucket = bucket_work(mdot, c, U, model.k, model.beta_deg)
    pre = loss_breakdown(w, replace(model, belt=replace(model.belt, efficiency=1.0)), mdot, c, 0.0, True)
    pre.pop("belt")
    pre.pop("gear mesh")
    P_trans = P_bucket - sum(pre.values())
    belt = belt_loss(w, model.belt, P_trans, model.housing_air_T)
    losses.update(pre)
    if model.drive_type == "gears":
        drive_loss = P_trans * model.gear_loss_fraction
        losses["belt"], losses["gear mesh"] = 0.0, drive_loss
    else:
        drive_loss = belt["power"]
        losses["belt"], losses["gear mesh"] = drive_loss, 0.0
    P_net = P_trans - drive_loss
    pct = {k: 100.0 * v / P_jet if P_jet > 0 else 0.0 for k, v in losses.items()}
    return {"omega": w, "rpm": w * 30 / math.pi, "U": U, "U_over_c": U / c if c else 0.0,
            "P_jet": P_jet, "P_bucket": P_bucket, "P_net": P_net, "losses": losses, "pct": pct,
            "M_rel": relative_mach(c, U, model.T0_jet), "belt_speed": belt["v"],
            "parasitic_total": sum(losses[k] for k in SHAFT_KEYS),
            "jet_total": sum(losses[k] for k in ("jet entrainment", "jet misalignment", "jet miss/slip"))}


def baseline_budgets(cfg=None, model: LossModel | None = None,
                     points=BASELINE_POINTS) -> list[tuple[float, dict]]:
    """loss_budget at each (t, rpm, mdot, c, T0) point, returned as [(t, budget), ...]."""
    if model is None:
        model = LossModel.from_config(cfg) if cfg is not None else LossModel()
    out = []
    for t, rpm, mdot, c, T0 in points:
        out.append((t, loss_budget(cfg, gas.rpm_to_rad_s(rpm), mdot, c, model=model, T0=T0)))
    return out


def run_average(values: list[float]) -> float:
    """Simpson average over the three equally spaced points (0, 15, 30 s)."""
    a, b, c = values
    return (a + 4.0 * b + c) / 6.0


def best_speed(mdot: float, c: float, model: LossModel, U_max: float = 120.0) -> tuple[float, float]:
    """Wheel speed [rad/s] maximising net power with all losses, rim speed capped at U_max."""
    r = model.geom.r_pitch
    ws = np.linspace(0.05 * c / r, min(0.6 * c, U_max) / r, 300)
    nets = [loss_budget(omega=w, mdot=mdot, c=c, model=model)["P_net"] for w in ws]
    i = int(np.argmax(nets))
    return float(ws[i]), float(nets[i])


def mitigation_variants(model: LossModel) -> dict[str, LossModel]:
    """Single design changes applied to the baseline model."""
    g, b = model.geom, model.bearing
    sanded_k = model.k + _k_gain_from_finish(model, ROUGHNESS["sanded_or_vapour_smoothed"])
    return {
        "stationary shroud around bucket path": replace(model, geom=replace(g, shroud=True)),
        "tight housing gap 3 mm (vs 10 mm)": replace(model, geom=replace(g, housing_gap=3e-3)),
        "exhaust vents: re-entrainment 5 % -> 1 %": replace(model, reentrain_fraction=0.01),
        "sand / smooth bucket surfaces": replace(model, k=sanded_k,
                                                 geom=replace(g, bucket_ks=ROUGHNESS["sanded_or_vapour_smoothed"])),
        "oil VG22 -> VG10": replace(model, bearing=replace(b, oil="VG10")),
        "oil VG22 -> VG5 spindle oil": replace(model, bearing=replace(b, oil="VG5")),
        "608-2Z ball bearings": replace(model, bearing=replace(b, kind="ball")),
        "6 mm shaft (bushings)": replace(model, bearing=replace(b, shaft_d=6e-3, length=10e-3,
                                                                diametral_clearance=12e-6)),
        "standoff 12 -> 6 mm, align to 0.1 mm": replace(model, geom=replace(g, standoff=6e-3,
                                                                           jet_lateral_offset=0.1e-3)),
        "24 buckets instead of 30 (windage only)": replace(model, geom=replace(g, n_buckets=24)),
    }


def _k_gain_from_finish(model: LossModel, ks_new: float) -> float:
    """Change of k from the parametric model when the bucket roughness changes (at start)."""
    t, rpm, mdot, c, T0 = BASELINE_POINTS[0]
    U = gas.rpm_to_rad_s(rpm) * model.geom.r_pitch
    kw = dict(jet_d=model.geom.jet_d, bucket_width=model.geom.bucket_width,
              bucket_radial=model.geom.bucket_radial, beta_deg=model.beta_deg)
    return bucket_k(ks_new, c, U, T0, **kw)["k"] - bucket_k(model.geom.bucket_ks, c, U, T0, **kw)["k"]


def rank_mitigations(cfg=None, points=BASELINE_POINTS, model: LossModel | None = None,
                     U_max: float = 120.0) -> list[tuple[str, float, float]]:
    """Rank design changes by run-average net power gained [W].

    Returns [(name, average W gained, W gained at start), ...] sorted, largest first.
    Includes 'operate nearer optimum U/c' (best wheel speed at each point with all losses,
    rim speed capped at U_max) and 'timing belt instead of classical V-belt'.
    """
    if model is None:
        model = LossModel.from_config(cfg) if cfg is not None else LossModel()

    def nets(m: LossModel) -> list[float]:
        return [b["P_net"] for _, b in baseline_budgets(cfg, m, points)]

    base = nets(model)
    rows = []
    for name, m in mitigation_variants(model).items():
        n = nets(m)
        rows.append((name, run_average(n) - run_average(base), n[0] - base[0]))
    vb = replace(model, belt=replace(model.belt, kind="v_belt_classical", wheel_pulley_d=60e-3))
    n = nets(vb)
    rows.append(("timing belt instead of classical V-belt", run_average(base) - run_average(n), base[0] - n[0]))
    opt = []
    for t, rpm, mdot, c, T0 in points:
        _, p = best_speed(mdot, c, replace(model, T0_jet=T0), U_max)
        opt.append(p)
    rows.append((f"operate nearer optimum U/c (rim <= {U_max:.0f} m/s)",
                 run_average(opt) - run_average(base), opt[0] - base[0]))
    rows.sort(key=lambda r: -r[1])
    return rows


def format_budget(budgets: list[tuple[float, dict]]) -> str:
    """Markdown table of W and % of jet power at each time point."""
    head = "| item | " + " | ".join(f"t = {t:.0f} s W (%)" for t, _ in budgets) + " |"
    sep = "|---|" + "---:|" * len(budgets)
    lines = [head, sep]

    def row(label, vals):
        lines.append(f"| {label} | " + " | ".join(vals) + " |")

    row("wheel rpm", [f"{b['rpm']:.0f}" for _, b in budgets])
    row("U (m/s), U/c", [f"{b['U']:.0f}, {b['U_over_c']:.2f}" for _, b in budgets])
    row("relative Mach (c-U)/a", [f"{b['M_rel']:.2f}" for _, b in budgets])
    row("jet power", [f"{b['P_jet']:.0f} (100)" for _, b in budgets])
    for key in FLOW_KEYS + SHAFT_KEYS:
        row(key, [f"{b['losses'][key]:.1f} ({b['pct'][key]:.1f})" for _, b in budgets])
    row("net to generator shaft", [f"{b['P_net']:.0f} ({100 * b['P_net'] / b['P_jet']:.1f})"
                                   for _, b in budgets])
    return "\n".join(lines)


def _demo() -> None:
    from .config import load_config
    cfg = load_config()
    model = LossModel.from_config(cfg)
    print("Loss budget, 200 mm Pelton baseline (W and % of jet power)\n")
    print(format_budget(baseline_budgets(cfg, model)))

    g250 = replace(model.geom, pitch_d=0.250, n_buckets=36)
    m250 = replace(model, geom=g250)
    pts250 = [(t, rpm * 0.8, md, c, T0) for t, rpm, md, c, T0 in BASELINE_POINTS]
    print("\n250 mm wheel, same rim speed (belt ratio 3.2), 36 buckets\n")
    print(format_budget(baseline_budgets(cfg, m250, pts250)))

    print("\nMitigations ranked by run-average watts gained (200 mm)\n")
    print("| change | avg W gained | W gained at start |\n|---|---:|---:|")
    for name, avg, start in rank_mitigations(cfg, model=model):
        print(f"| {name} | {avg:.1f} | {start:.1f} |")

    v = mitigation_variants(model)
    comb = replace(model, geom=replace(model.geom, shroud=True, standoff=6e-3, jet_lateral_offset=0.1e-3,
                                       bucket_ks=ROUGHNESS["sanded_or_vapour_smoothed"]),
                   k=v["sand / smooth bucket surfaces"].k, reentrain_fraction=0.01,
                   bearing=replace(model.bearing, oil="VG5"))
    base_n = [b["P_net"] for _, b in baseline_budgets(cfg, model)]
    comb_n = [b["P_net"] for _, b in baseline_budgets(cfg, comb)]
    best_n = [best_speed(md, c, replace(comb, T0_jet=T0))[1] for _, _, md, c, T0 in BASELINE_POINTS]
    print(f"\nCombined (shroud, vents, sanded, VG5, standoff/alignment): net "
          + ", ".join(f"{a:.0f}->{b:.0f} W" for a, b in zip(base_n, comb_n))
          + f"; run average {run_average(base_n):.0f} -> {run_average(comb_n):.0f} W"
          + f"; with best speed {run_average(best_n):.0f} W")

    print("\nBucket windage range at start (Cd_eff low / nominal / high):")
    w0 = gas.rpm_to_rad_s(BASELINE_POINTS[0][1])
    for cd in BUCKET_CD:
        for shroud in (False, True):
            bw = bucket_windage(w0, 0.1, 30, 27e-3, 16e-3, cd, shroud)
            print(f"  {cd:8s} Cd={bw['Cd']:.2f} shroud={shroud!s:5s} P={bw['power']:.0f} W")

    print("\nBest wheel speed with losses (rim <= 120 m/s):")
    for t, rpm, mdot, c, T0 in BASELINE_POINTS:
        w, p = best_speed(mdot, c, replace(model, T0_jet=T0))
        print(f"  t={t:4.0f} s  best {w * 30 / math.pi:6.0f} rpm  U/c={w * model.geom.r_pitch / c:.2f}  "
              f"net {p:5.0f} W")

    print("\nBucket k vs finish at start (parametric):")
    t, rpm, mdot, c, T0 = BASELINE_POINTS[0]
    U = gas.rpm_to_rad_s(rpm) * model.geom.r_pitch
    for name, ks in ROUGHNESS.items():
        r = bucket_k(ks, c, U, T0)
        print(f"  {name:28s} ks={ks * 1e3:5.3f} mm  k={r['k']:.3f}  (friction {r['k_friction']:.3f}, "
              f"shock {r['k_shock']:.3f}, M_rel {r['M_rel']:.2f})")

    print("\nDisc windage regimes at 9600 rpm, r = 92 mm:")
    for gap in (None, 30e-3, 10e-3, 3e-3, 1e-3):
        d = disc_windage(gas.rpm_to_rad_s(9600), 0.092, gap)
        print(f"  gap={'free' if gap is None else f'{gap * 1e3:.0f} mm':6s} Re={d['Re']:.2e} "
              f"Cm={d['Cm']:.5f} regime={d['regime']:15s} P={d['power']:.1f} W")

    print("\nBearings at 9600 rpm (2 bushings, 8 mm shaft, 14 mm long, 0.016 mm diametral):")
    for oil in OIL_GRADES:
        for T_C in (20.0, 40.0):
            spec = BearingSpec(oil=oil, oil_T_C=T_C)
            b = bearing_torque(gas.rpm_to_rad_s(9600), spec, 20.0)
            mu, nu = oil_viscosity(oil, T_C)
            print(f"  {oil:5s} {T_C:4.0f} C nu={nu:6.1f} cSt  S={b['S']:.2f}  "
                  f"T={b['torque'] * 1e3:.1f} mN m  P={b['torque'] * gas.rpm_to_rad_s(9600):.1f} W")
    b = bearing_torque(gas.rpm_to_rad_s(9600), BearingSpec(kind="ball"), 20.0)
    print(f"  608-2Z ball pair: T={b['torque'] * 1e3:.1f} mN m  P={b['torque'] * gas.rpm_to_rad_s(9600):.1f} W")

    print("\nBelt speed at 9600 rpm on the wheel pulley:")
    for kind, d in (("timing_gt2_2mm", 0.016), ("timing_gt3_3mm", 0.024), ("timing_htd_5m", 0.035),
                    ("poly_v_pj", 0.030), ("v_belt_classical", 0.060), ("timing_gt3_3mm", 0.100)):
        bl = belt_loss(gas.rpm_to_rad_s(9600), BeltSpec(kind=kind, wheel_pulley_d=d), 1000.0)
        print(f"  {kind:17s} d={d * 1e3:5.0f} mm  v={bl['v']:5.1f} m/s (typ. max {bl['v_max']:.0f})  "
              f"loss at 1 kW {bl['power']:.1f} W  over-speed={bl['over_speed']}")

    print("\nExhaust vent area (v = 15 m/s, x2.5 for entrained air):")
    for t, rpm, mdot, c, T0 in BASELINE_POINTS[:1]:
        print(f"  mdot={mdot} kg/s -> {exhaust_vent_area(mdot) * 1e4:.0f} cm^2")


if __name__ == "__main__":
    _demo()
