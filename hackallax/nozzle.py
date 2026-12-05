"""Nozzle and free-jet properties for the air impulse wheel.

All SI: pressures in Pa absolute, temperatures in K, lengths in m, speeds in m/s.
Functions take the nozzle *inlet* stagnation state (p0, T0), which the supply model
(`hackallax.supply`) provides as `p_nozzle_in`, `T_nozzle_in`.

Where the losses live in the nozzle
-----------------------------------
Everything below lumps nozzle losses into two numbers:

* ``cd`` (discharge coefficient, default 0.95): mass flow actually passed relative to an
  ideal throat of the same area. Set by the inlet shape: a sharp-edged inlet (drilled
  hole straight off a flat face) gives ~0.8-0.85 because of the vena contracta; a
  smooth radiused or conical convergence (inlet radius >= throat diameter) gives
  0.95-0.98.
* ``ke_efficiency`` (default from config, 0.70): fraction of the ideal isentropic jet
  kinetic energy that ends up in the jet, c = sqrt(ke_eff) * c_ideal. It collects
  wall friction (surface finish: ream/polish the bore, Ra < 1 um matters because the
  nozzle is tiny and the Reynolds number per length is huge), shock/expansion losses
  of a converging nozzle running far from PR 1.89 (the expansion happens outside the
  nozzle in shock cells, and the jet is not uniform), separation in an over-expanded
  diverging section, and misalignment (a jet that hits the bucket off the splitter
  or at an angle wastes cos^2-type fractions of the energy and spills air).
  70 % is a conservative number for a plain converging nozzle at PR ~ 14; a decent
  converging-diverging nozzle near its design point is ~0.85-0.95.

Manufacturing notes
-------------------
Per the design notes: aluminum (6061) or brass (360, machines very well), turned from
hex bar with a 1/4 NPT male thread at the inlet. Throat ~3.5 mm drilled undersize and
reamed; the convergence is a radiused or 30-45 deg included cone; any diverging section
is a shallow taper (7-10 deg half-angle) cut with a small boring bar or a ground taper
reamer. Keep the throat edge sharp-free (no burr) and the bore concentric to the thread
so the jet axis is the thread axis; a misaligned jet is a loss you cannot tune out.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from . import gas

DEFAULT_NOZZLE_CD = 0.95
SUMMERFIELD_RATIO = 0.4   # p_exit / p_amb below which flow separation in the nozzle is likely


@dataclass
class JetState:
    """Jet properties. Array-valued fields have the shape of the p0 input.

    pressure_ratio:     p0 / p_amb [-]
    mdot:               mass flow, all nozzles [kg/s]
    c_ideal:            fully expanded isentropic jet speed [m/s]
    c:                  actual jet speed sqrt(ke_eff) * c_ideal [m/s]
    mach_expanded:      fully expanded jet Mach (isentropic) [-]
    area_ratio_expanded: A/A* of the fully expanded jet [-]
    d_expanded:         fully expanded jet diameter, per nozzle [m]
    exit_d:             nozzle exit diameter used [m]
    mach_exit:          Mach number at the nozzle exit plane [-]
    p_exit:             static pressure at the exit plane [Pa]
    expansion:          'subsonic', 'under', 'matched' or 'over' (per element)
    separation_likely:  over-expanded with p_exit < 0.4 p_amb (Summerfield, approximate)
    thrust:             mdot*V_exit + (p_exit - p_amb)*A_exit, all nozzles [N]
    jet_power:          0.5 * mdot * c^2 [W]
    """

    pressure_ratio: np.ndarray
    mdot: np.ndarray
    c_ideal: np.ndarray
    c: np.ndarray
    mach_expanded: np.ndarray
    area_ratio_expanded: np.ndarray
    d_expanded: np.ndarray
    exit_d: float
    mach_exit: np.ndarray
    p_exit: np.ndarray
    expansion: np.ndarray
    separation_likely: np.ndarray
    thrust: np.ndarray
    jet_power: np.ndarray


def supersonic_mach_from_area_ratio(ar: float, gamma: float = gas.GAMMA) -> float:
    """Supersonic root M > 1 of A/A* = ar."""
    if ar <= 1.0:
        return 1.0
    return brentq(lambda M: gas.area_ratio(M, gamma) - ar, 1.0 + 1e-9, 50.0)


def subsonic_mach_from_area_ratio(ar: float, gamma: float = gas.GAMMA) -> float:
    """Subsonic root M < 1 of A/A* = ar."""
    if ar <= 1.0:
        return 1.0
    return brentq(lambda M: gas.area_ratio(M, gamma) - ar, 1e-6, 1.0 - 1e-12)


def _p_ratio_from_mach(M, gamma: float = gas.GAMMA):
    """p / p0 for isentropic flow at Mach M."""
    return (1.0 + 0.5 * (gamma - 1.0) * np.asarray(M) ** 2) ** (-gamma / (gamma - 1.0))


def jet_state(
    p0,
    T0,
    p_amb: float = gas.P_ATM,
    throat_d: float = 3.5e-3,
    ke_efficiency: float = 0.70,
    exit_d: float | None = None,
    cd: float = DEFAULT_NOZZLE_CD,
    count: int = 1,
    gamma: float = gas.GAMMA,
    R: float = gas.R_AIR,
) -> JetState:
    """Jet produced by `count` identical nozzles fed at stagnation (p0 [Pa], T0 [K]).

    Converging nozzle if `exit_d` is None or equal to `throat_d`; otherwise a
    converging-diverging nozzle with exit diameter `exit_d` [m].

    Assumptions:
    * Mass flow is the throat orifice flow (gas.orifice_mdot) to p_amb with `cd`. For a
      C-D nozzle this slightly underestimates the flow in the narrow band
      1 < PR < 1.89 where a diffuser lets the throat choke early; irrelevant at PR 5-14.
    * Exit-plane state is isentropic and 1-D. The over-expanded case reports the
      isentropic supersonic exit pressure; when that is far below p_amb a shock sits in
      the nozzle and the real exit state differs (flagged by `separation_likely`).
    * Velocity losses are applied as sqrt(ke_efficiency) to both the fully expanded jet
      speed `c` and the exit-plane velocity used in the thrust.
    """
    p0 = np.asarray(p0, dtype=float)
    T0 = np.asarray(T0, dtype=float) * np.ones_like(p0)
    pr = p0 / p_amb
    pr_c = 1.0 / gas.critical_pressure_ratio(gamma)
    cp = gamma * R / (gamma - 1.0)
    A_t = np.pi * throat_d**2 / 4.0
    mdot = np.asarray(gas.orifice_mdot(A_t * count, p0, T0, p_amb, Cd=cd, gamma=gamma, R=R), dtype=float)

    pr1 = np.maximum(pr, 1.0)
    c_ideal = np.asarray(gas.ideal_jet_speed(T0, pr1, gamma, cp), dtype=float)
    c = np.sqrt(ke_efficiency) * c_ideal
    M_exp = np.asarray(gas.mach_from_pressure_ratio(pr1, gamma), dtype=float)
    choked = pr >= pr_c
    ar_exp = np.where(choked, gas.area_ratio(np.maximum(M_exp, 1e-6), gamma), 1.0)
    d_exp = throat_d * np.sqrt(ar_exp)

    if exit_d is None:
        exit_d = throat_d
    ar_exit = (exit_d / throat_d) ** 2
    A_e = A_t * ar_exit

    if ar_exit <= 1.0 + 1e-9:
        # Converging: sonic exit when choked, else exit static = p_amb.
        M_e = np.where(choked, 1.0, M_exp)
        p_e = np.where(choked, p0 / pr_c, p_amb)
        expansion = np.where(choked, np.where(np.isclose(pr, pr_c, rtol=0.02), "matched", "under"), "subsonic")
    else:
        M_sup = supersonic_mach_from_area_ratio(ar_exit, gamma)
        M_sub = subsonic_mach_from_area_ratio(ar_exit, gamma)
        pe_sup = p0 * _p_ratio_from_mach(M_sup, gamma)
        # Below this PR the whole nozzle is subsonic (venturi); exit static = p_amb.
        pr_sub_limit = 1.0 / _p_ratio_from_mach(M_sub, gamma)
        subsonic = pr < pr_sub_limit
        M_e = np.where(subsonic, M_exp, M_sup)
        p_e = np.where(subsonic, p_amb, pe_sup)
        rel = pe_sup / p_amb
        expansion = np.where(subsonic, "subsonic",
                             np.where(np.abs(rel - 1.0) < 0.03, "matched", np.where(rel > 1.0, "under", "over")))
    expansion = np.asarray(expansion)
    separation_likely = (expansion == "over") & (p_e < SUMMERFIELD_RATIO * p_amb)

    T_e = gas.static_temperature(T0, M_e, gamma)
    V_e = np.sqrt(ke_efficiency) * M_e * np.sqrt(gamma * R * T_e)
    thrust = mdot * V_e + (p_e - p_amb) * A_e * count
    jet_power = 0.5 * mdot * c**2

    return JetState(
        pressure_ratio=pr, mdot=mdot, c_ideal=c_ideal, c=c, mach_expanded=M_exp,
        area_ratio_expanded=np.asarray(ar_exp), d_expanded=np.asarray(d_exp), exit_d=exit_d,
        mach_exit=np.asarray(M_e, dtype=float), p_exit=np.asarray(p_e, dtype=float),
        expansion=expansion, separation_likely=np.asarray(separation_likely),
        thrust=np.asarray(thrust), jet_power=np.asarray(jet_power),
    )


@dataclass
class DivergingDesign:
    """A converging-diverging nozzle sized for one design inlet pressure.

    exit_d [m], area_ratio [-], exit_mach [-], half_angle_deg, length [m] (throat to
    exit, conical). Off-design arrays are evaluated at `p0_offdesign` [Pa]:
    p_exit_over_amb [-], expansion flags, separation_likely (Summerfield, approximate).
    """

    p0_design: float
    throat_d: float
    exit_d: float
    area_ratio: float
    exit_mach: float
    half_angle_deg: float
    length: float
    p0_offdesign: np.ndarray
    p_exit_over_amb: np.ndarray
    expansion: np.ndarray
    separation_likely: np.ndarray
    thrust_cd: np.ndarray        # ideal (loss-free) thrust with the diverging section [N]
    thrust_converging: np.ndarray  # ideal thrust, same inlet states, plain converging nozzle [N]


def design_diverging_section(
    p0_design: float,
    T0: float,
    throat_d: float,
    p_amb: float = gas.P_ATM,
    half_angle_deg: float = 8.0,
    p0_offdesign=None,
    cd: float = DEFAULT_NOZZLE_CD,
) -> DivergingDesign:
    """Size a conical diverging section to fully expand at `p0_design` [Pa].

    The tank falls through the run (nozzle inlet ~186 -> ~62 psig on the baseline), so
    design for a representative pressure (e.g. the run mean), not the start. Above the
    design pressure the nozzle is under-expanded (harmless, a bit of KE left in shock
    cells); below it the nozzle is over-expanded. A Summerfield-type criterion,
    p_exit < ~0.4 p_amb, is used to flag likely flow separation / a shock inside the
    nozzle. It is approximate (real values ~0.25-0.45 depending on geometry and
    Reynolds number); short small nozzles tend to separate earlier and asymmetrically,
    which steers the jet, so stay well clear of it.

    Half-angle 7-10 deg is a good compromise: shallower is longer with more friction;
    steeper risks separation and gives divergence (cos-loss) in the jet.
    Length = (r_exit - r_throat) / tan(half_angle).
    `p0_offdesign` defaults to 62..186 psig in 9 steps.

    The thrust comparison is loss-free (ke_efficiency = 1) for both nozzles, so it
    isolates the expansion effect: the diverging section gains above the design
    pressure and loses (negative pressure thrust) below it. Its real benefit is a
    higher achievable ke_efficiency than a converging nozzle at PR ~ 10, which this
    1-D model cannot predict; choose ke_efficiency in `jet_state` accordingly.
    """
    pr = p0_design / p_amb
    M = float(gas.mach_from_pressure_ratio(pr))
    ar = float(gas.area_ratio(M)) if M > 1.0 else 1.0
    exit_d = throat_d * np.sqrt(ar)
    length = (exit_d - throat_d) / 2.0 / np.tan(np.radians(half_angle_deg))
    if p0_offdesign is None:
        p0_offdesign = gas.psig_to_pa(np.linspace(62.0, 186.0, 9))
    p0_offdesign = np.asarray(p0_offdesign, dtype=float)
    js = jet_state(p0_offdesign, T0, p_amb, throat_d, 1.0, exit_d=exit_d, cd=cd)
    jc = jet_state(p0_offdesign, T0, p_amb, throat_d, 1.0, exit_d=None, cd=cd)
    return DivergingDesign(
        p0_design=p0_design, throat_d=throat_d, exit_d=float(exit_d), area_ratio=ar, exit_mach=M,
        half_angle_deg=half_angle_deg, length=float(length), p0_offdesign=p0_offdesign,
        p_exit_over_amb=js.p_exit / p_amb, expansion=js.expansion,
        separation_likely=js.separation_likely, thrust_cd=js.thrust, thrust_converging=jc.thrust,
    )


def jet_spread(
    standoff,
    jet_d: float,
    core_length_d: float = 8.0,
    core_spread: float = 0.04,
    far_spread: float = 0.10,
):
    """Approximate outer jet diameter [m] at distance `standoff` [m] from the nozzle exit.

    `jet_d` should be the fully expanded jet diameter (JetState.d_expanded): an
    under-expanded jet reaches roughly that diameter within 1-2 throat diameters through
    its first expansion fan / shock cell.

    Model (stated assumption, order-of-magnitude only):
    * Potential core of length core_length_d * jet_d (supersonic jets have longer cores
      than the ~5-6 d of subsonic jets; 8 d assumed). Inside it the outer edge of the
      mixing layer grows at dr/dx = core_spread = 0.04 (incompressible shear layer
      spreads ~0.08 per side in thickness; compressibility at convective Mach ~0.7-1
      roughly halves that, and about half the layer grows outward).
    * Beyond the core the jet becomes a self-similar round jet with outer radius
      growing at dr/dx = far_spread = 0.10.

    At the design standoff (10-15 mm, ~2-3 jet diameters) this gives ~20-35 % growth in
    the *outer* diameter; the momentum-carrying core stays close to jet_d. Size buckets
    on the outer value and keep standoff short.
    """
    x = np.asarray(standoff, dtype=float)
    L = core_length_d * jet_d
    r = 0.5 * jet_d + core_spread * np.minimum(x, L) + far_spread * np.maximum(x - L, 0.0)
    out = 2.0 * r
    return float(out) if out.ndim == 0 else out


if __name__ == "__main__":
    T0 = 293.0
    psig = np.array([186.0, 150.0, 108.0, 80.0, 62.0])
    js = jet_state(gas.psig_to_pa(psig), T0, throat_d=3.5e-3, ke_efficiency=0.70)
    print("Converging 3.5 mm nozzle, T0 = 293 K")
    print(f"{'p0 psig':>8} {'PR':>6} {'mdot g/s':>9} {'c_ideal':>8} {'c':>6} {'M_exp':>6} {'d_exp mm':>9} "
          f"{'F N':>6} {'P_jet W':>8}")
    for i, p in enumerate(psig):
        print(f"{p:8.0f} {js.pressure_ratio[i]:6.2f} {1e3 * js.mdot[i]:9.2f} {js.c_ideal[i]:8.0f} {js.c[i]:6.0f} "
              f"{js.mach_expanded[i]:6.2f} {1e3 * js.d_expanded[i]:9.2f} {js.thrust[i]:6.2f} {js.jet_power[i]:8.0f}")
    dd = design_diverging_section(gas.psig_to_pa(115.0), T0, 3.5e-3)
    print(f"\nC-D design at 115 psig: exit {1e3 * dd.exit_d:.2f} mm, AR {dd.area_ratio:.2f}, "
          f"M {dd.exit_mach:.2f}, length {1e3 * dd.length:.1f} mm at {dd.half_angle_deg} deg")
    print(f"{'p0 psig':>8} {'pe/pamb':>8} {'regime':>9} {'sep?':>5} {'F_cd':>6} {'F_conv':>7}")
    for i, p in enumerate(gas.pa_to_psig(dd.p0_offdesign)):
        print(f"{p:8.0f} {dd.p_exit_over_amb[i]:8.2f} {dd.expansion[i]:>9} {str(dd.separation_likely[i]):>5} "
              f"{dd.thrust_cd[i]:6.2f} {dd.thrust_converging[i]:7.2f}")
    print("\nJet spread for a 5.3 mm jet:")
    for x in (0.0, 0.010, 0.012, 0.015, 0.030, 0.060):
        print(f"  standoff {1e3 * x:5.1f} mm -> outer d {1e3 * jet_spread(x, 5.3e-3):5.2f} mm")
