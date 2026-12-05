"""Air supply: tank blowdown through a hose restriction into the nozzle(s).

Model (quasi-steady, SI units, pressures Pa absolute):

    tank (V, polytropic p/rho^n = const)
      -> optional pressure regulator (outlet held at the set pressure while the tank is
         above set + dropout; below that it is wide open and passes p_tank - dropout)
      -> supply restriction (hose + quick-disconnects as one equivalent orifice, Cd_r A_r)
      -> small plenum at the nozzle inlet (p_n; velocity negligible, so p_n ~ stagnation)
      -> nozzle throat(s) (count x Cd_n A_n) -> ambient

The plenum stagnation temperature equals the tank temperature (adiabatic throttling of an
ideal gas). At each instant p_n is found with brentq so that
mdot_restriction(p_tank -> p_n) = mdot_nozzle(p_n -> p_amb); either restriction may be the
choke (or both). The tank mass then follows dm/dt = -mdot (solve_ivp), with
p = p0 (m/m0)^n and T = T0 (m/m0)^(n-1).

Note: the restriction is treated as an orifice whose total pressure loss is not recovered.
Real hoses are partly friction (Fanno) losses; an equivalent orifice fitted to a
measurement (`fit_restriction`) captures them well enough over the operating range.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq, least_squares

from . import gas
from .config import DesignConfig
from .nozzle import DEFAULT_NOZZLE_CD, jet_state


# ---- steady series flow ------------------------------------------------------

@dataclass
class SupplyState:
    """Instantaneous supply state.

    p_tank, p_nozzle_in [Pa abs]; T_tank, T_nozzle_in [K] (stagnation); mdot [kg/s] total;
    which_choked: 'restriction', 'nozzle', 'both' or 'none'.
    """

    p_tank: float
    T_tank: float
    p_nozzle_in: float
    T_nozzle_in: float
    mdot: float
    which_choked: str
    p_regulated: float | None = None   # regulator outlet [Pa abs], None without a regulator
    regulating: bool = False           # True while the regulator holds its set pressure


def regulator_outlet(p_tank: float, cfg: DesignConfig) -> tuple[float, bool]:
    """(pressure feeding the hose [Pa abs], regulating?) for an ideal regulator.

    Ideal means no droop with flow: the outlet sits at the set pressure while the tank is at
    least `regulator_dropout` above it, and follows p_tank - dropout once the tank falls
    below that. Real regulators droop a few psi as flow rises; measure it if it matters.
    """
    reg = getattr(cfg.supply, "regulator_p", None)
    if reg is None:
        return p_tank, False
    if getattr(cfg.supply, "regulator_unlimited", False):
        return reg, True
    drop = getattr(cfg.supply, "regulator_dropout", 0.0)
    if p_tank - drop >= reg:
        return reg, True
    return max(p_tank - drop, cfg.run.p_ambient), False


def _area(d: float) -> float:
    return np.pi * d * d / 4.0


def _series_flow(p_t: float, T_t: float, cda_r: float, cda_n: float | None, p_amb: float
                 ) -> tuple[float, float, str]:
    """(p_n, mdot, which_choked) for the restriction (Cd*A = cda_r [m^2]) in series with the
    nozzle (cda_n [m^2], all nozzles); cda_n None means the restriction discharges straight
    to p_amb."""
    pcrit = gas.critical_pressure_ratio()
    if p_t <= p_amb * (1.0 + 1e-9):
        return p_amb, 0.0, "none"
    if cda_n is None:
        m = gas.orifice_mdot(cda_r, p_t, T_t, p_amb)
        return p_amb, m, ("restriction" if p_amb / p_t <= pcrit else "none")

    def f(p_n: float) -> float:
        return gas.orifice_mdot(cda_r, p_t, T_t, p_n) - gas.orifice_mdot(cda_n, p_n, T_t, p_amb)

    p_n = brentq(f, p_amb, p_t, xtol=1e-6, rtol=1e-12)
    m = gas.orifice_mdot(cda_n, p_n, T_t, p_amb)
    r_ch = p_n / p_t <= pcrit
    n_ch = p_amb / p_n <= pcrit
    which = "both" if (r_ch and n_ch) else "restriction" if r_ch else "nozzle" if n_ch else "none"
    return p_n, m, which


def _cdas(cfg: DesignConfig, nozzle_cd: float) -> tuple[float, float]:
    cda_r = cfg.supply.restriction_cd * _area(cfg.supply.restriction_d)
    cda_n = nozzle_cd * _area(cfg.nozzle.throat_d) * cfg.nozzle.count
    return cda_r, cda_n


def supply_state(p_tank: float, T_tank: float, cfg: DesignConfig,
                 nozzle_cd: float = DEFAULT_NOZZLE_CD) -> SupplyState:
    """Steady state of restriction + nozzle(s) for a given tank state (Pa abs, K)."""
    cda_r, cda_n = _cdas(cfg, nozzle_cd)
    p_up, regulating = regulator_outlet(p_tank, cfg)
    p_n, m, which = _series_flow(p_up, T_tank, cda_r, cda_n, cfg.run.p_ambient)
    return SupplyState(p_tank, T_tank, p_n, T_tank, m, which,
                       p_up if cfg.supply.regulator_p is not None else None, regulating)


# ---- blowdown ----------------------------------------------------------------

@dataclass
class BlowdownResult:
    """Time history of a blowdown. Arrays share the time base `t` [s].

    Pressures Pa abs, temperatures K, mdot kg/s, masses kg. `which_choked` is an array of
    strings. Use `at(t)` for an exact state at any time in [0, t_end] and `interp(name, t)`
    for fast linear interpolation of one field.
    """

    t: np.ndarray
    p_tank: np.ndarray
    T_tank: np.ndarray
    p_nozzle_in: np.ndarray
    T_nozzle_in: np.ndarray
    mdot: np.ndarray
    mass_remaining: np.ndarray
    mass_delivered: np.ndarray
    which_choked: np.ndarray
    regulating: np.ndarray | None = None   # bool per time point, None without a regulator
    _state_at: Callable[[float], SupplyState] | None = field(default=None, repr=False)

    def interp(self, name: str, t):
        """Linear interpolation of field `name` at time(s) t [s]."""
        return np.interp(t, self.t, getattr(self, name))

    def at(self, t: float) -> SupplyState:
        """Supply state at time t [s] from the ODE dense output (exact to solver tolerance)."""
        if self._state_at is None:
            raise RuntimeError("no dense output stored")
        return self._state_at(float(t))


def _blowdown_core(volume: float, p0: float, T0: float, n: float, cda_r: float,
                   cda_n: float | None, p_amb: float, t_eval: np.ndarray,
                   regulator: Callable[[float], tuple[float, bool]] | None = None) -> BlowdownResult:
    R = gas.R_AIR
    m0 = p0 * volume / (R * T0)

    def tank(m: float) -> tuple[float, float]:
        x = max(m / m0, 0.0)
        return p0 * x**n, T0 * x ** (n - 1.0)

    def state(m: float) -> SupplyState:
        p_t, T_t = tank(m)
        if regulator is None:
            p_up, reg_on, p_reg = p_t, False, None
        else:
            p_up, reg_on = regulator(p_t)
            p_reg = p_up
        p_n, mdot, which = _series_flow(p_up, T_t, cda_r, cda_n, p_amb)
        return SupplyState(p_t, T_t, p_n, T_t, mdot, which, p_reg, reg_on)

    def rhs(_t, y):
        return [-state(y[0]).mdot]

    sol = solve_ivp(rhs, (t_eval[0], t_eval[-1]), [m0], t_eval=t_eval, dense_output=True,
                    rtol=1e-8, atol=1e-10, method="RK45")
    if not sol.success:
        raise RuntimeError(sol.message)
    states = [state(m) for m in sol.y[0]]
    m = sol.y[0]
    return BlowdownResult(
        t=sol.t,
        p_tank=np.array([s.p_tank for s in states]),
        T_tank=np.array([s.T_tank for s in states]),
        p_nozzle_in=np.array([s.p_nozzle_in for s in states]),
        T_nozzle_in=np.array([s.T_nozzle_in for s in states]),
        mdot=np.array([s.mdot for s in states]),
        mass_remaining=m,
        mass_delivered=m0 - m,
        which_choked=np.array([s.which_choked for s in states]),
        regulating=None if regulator is None else np.array([s.regulating for s in states]),
        _state_at=lambda tt: state(float(sol.sol(tt)[0])),
    )


def blowdown(cfg: DesignConfig, t_end: float | None = None, n_points: int = 301,
             nozzle_cd: float = DEFAULT_NOZZLE_CD, polytropic_n: float | None = None
             ) -> BlowdownResult:
    """Blow the tank down through restriction + nozzle(s) from cfg.tank's initial state.

    t_end [s] defaults to cfg.run.duration. polytropic_n overrides cfg.tank.polytropic_n.
    """
    t_end = cfg.run.duration if t_end is None else t_end
    cda_r, cda_n = _cdas(cfg, nozzle_cd)
    if cfg.supply.regulator_p is not None and cfg.supply.regulator_unlimited:
        return _constant_supply(cfg, cda_r, cda_n, np.linspace(0.0, t_end, n_points))
    n = cfg.tank.polytropic_n if polytropic_n is None else polytropic_n
    reg = None if cfg.supply.regulator_p is None else (lambda p_t: regulator_outlet(p_t, cfg))
    return _blowdown_core(cfg.tank.volume, cfg.tank.p0, cfg.tank.T0, n, cda_r, cda_n,
                          cfg.run.p_ambient, np.linspace(0.0, t_end, n_points), regulator=reg)


def _constant_supply(cfg: DesignConfig, cda_r: float, cda_n: float | None, t: np.ndarray) -> BlowdownResult:
    """Regulator outlet held at its set pressure and the tank temperature for the whole run.

    This is the "regulator never drops out" assumption: steady flow, constant nozzle inlet.
    The tank is not tracked; mass_remaining is the initial tank mass minus what was delivered
    and can go negative if the assumption is not physically possible for the real tank.
    """
    T0 = cfg.tank.T0
    p_reg = cfg.supply.regulator_p
    p_n, mdot, which = _series_flow(p_reg, T0, cda_r, cda_n, cfg.run.p_ambient)
    st = SupplyState(p_reg, T0, p_n, T0, mdot, which, p_reg, True)
    m0 = cfg.tank.p0 * cfg.tank.volume / (gas.R_AIR * T0)
    one = np.ones_like(t)
    return BlowdownResult(
        t=t, p_tank=p_reg * one, T_tank=T0 * one, p_nozzle_in=p_n * one, T_nozzle_in=T0 * one,
        mdot=mdot * one, mass_remaining=m0 - mdot * t, mass_delivered=mdot * t,
        which_choked=np.array([which] * len(t)), regulating=np.ones(len(t), bool),
        _state_at=lambda _tt: st)


def polytropic_sensitivity(cfg: DesignConfig, ns=(1.0, 1.25, 1.4), t_end: float | None = None,
                           nozzle_cd: float = DEFAULT_NOZZLE_CD) -> dict[float, BlowdownResult]:
    """Blowdowns for several polytropic exponents (1.0 isothermal .. 1.4 adiabatic)."""
    return {n: blowdown(cfg, t_end, nozzle_cd=nozzle_cd, polytropic_n=n) for n in ns}


# ---- fitting the restriction ---------------------------------------------------

@dataclass
class RestrictionFit:
    """Fitted equivalent restriction.

    cda [m^2] effective Cd*A; d_equiv [m] orifice diameter for the assumed `cd`;
    polytropic_n (fitted or as given); rms_residual in psi for curve fits (0 for a
    single-point fit); scfm_at_90psig: choked flow of this restriction at 90 psig, 293 K.
    """

    cda: float
    cd: float
    d_equiv: float
    polytropic_n: float | None = None
    rms_residual_psi: float = 0.0
    scfm_at_90psig: float = 0.0


def restriction_scfm(cda: float, p_up_psig: float = 90.0, T_up: float = gas.T_STD,
                     p_down: float = gas.P_ATM) -> float:
    """Flow [SCFM] through an equivalent orifice of Cd*A = cda [m^2]."""
    return gas.mdot_to_scfm(gas.orifice_mdot(cda, gas.psig_to_pa(p_up_psig), T_up, p_down))


def _make_fit(cda: float, cd: float, n=None, rms=0.0) -> RestrictionFit:
    return RestrictionFit(cda=cda, cd=cd, d_equiv=float(np.sqrt(4.0 * cda / (np.pi * cd))),
                          polytropic_n=n, rms_residual_psi=rms, scfm_at_90psig=restriction_scfm(cda))


def fit_restriction(
    cd: float = 0.8,
    *,
    mdot: float | None = None,
    scfm: float | None = None,
    p_up_psig: float | None = None,
    p_down: float = gas.P_ATM,
    T_up: float = gas.T_STD,
    t=None,
    p_tank_psig=None,
    volume: float | None = None,
    T0: float = gas.T_STD,
    polytropic_n: float = 1.25,
    fit_n: bool = False,
    nozzle_cda: float | None = None,
    p_amb: float = gas.P_ATM,
) -> RestrictionFit:
    """Back out the hose's equivalent orifice from a measurement.

    (a) Point flow: give `mdot` [kg/s] or `scfm`, the upstream pressure `p_up_psig` and
        optionally the downstream pressure `p_down` [Pa abs] and upstream temperature
        `T_up` [K]. Cd*A follows directly (flow is linear in Cd*A).
    (b) Decay curve: give arrays `t` [s] and `p_tank_psig` logged while the tank discharges
        through the hose, the tank `volume` [m^3], initial temperature `T0` [K], and
        optionally `nozzle_cda` [m^2] (Cd*A of a known nozzle on the hose end; None = open
        hose to p_amb). Cd*A (and polytropic n if `fit_n`) are found by least squares on
        the blowdown model, starting from the first logged pressure.

    In both cases `cd` only converts the result to an equivalent diameter
    d = sqrt(4 Cd*A / (pi cd)).
    """
    if t is None:
        if p_up_psig is None or (mdot is None) == (scfm is None):
            raise ValueError("point fit needs p_up_psig and exactly one of mdot / scfm")
        m = mdot if mdot is not None else gas.scfm_to_mdot(scfm)
        unit = gas.orifice_mdot(1.0, gas.psig_to_pa(p_up_psig), T_up, p_down)
        return _make_fit(float(m / unit), cd)

    if p_tank_psig is None or volume is None:
        raise ValueError("decay fit needs t, p_tank_psig and volume")
    t = np.asarray(t, dtype=float)
    p_meas = np.asarray(p_tank_psig, dtype=float)
    t_eval = t - t[0]
    p0 = gas.psig_to_pa(p_meas[0])

    def model(x):
        cda = np.exp(x[0])
        n = x[1] if fit_n else polytropic_n
        res = _blowdown_core(volume, p0, T0, n, cda, nozzle_cda, p_amb, t_eval)
        return gas.pa_to_psig(res.p_tank) - p_meas

    # initial guess: from the initial slope with an all-choked restriction
    dpdt = (p_meas[min(5, len(p_meas) - 1)] - p_meas[0]) / max(t_eval[min(5, len(t_eval) - 1)], 1e-9)
    m_dot0 = -dpdt * gas.PSI * volume / (polytropic_n * gas.R_AIR * T0)
    cda0 = max(m_dot0 * np.sqrt(T0) / (gas.choked_flux_constant() * p0), 1e-8)
    x0 = [np.log(cda0)] + ([polytropic_n] if fit_n else [])
    lb = [np.log(1e-9)] + ([1.0] if fit_n else [])
    ub = [np.log(1e-3)] + ([1.4] if fit_n else [])
    x0 = np.clip(x0, np.array(lb) + 1e-6, np.array(ub) - 1e-6)
    sol = least_squares(model, x0, bounds=(lb, ub), x_scale=[0.1] + ([0.05] if fit_n else []))
    rms = float(np.sqrt(np.mean(sol.fun**2)))
    return _make_fit(float(np.exp(sol.x[0])), cd, float(sol.x[1]) if fit_n else polytropic_n, rms)


# ---- throat sweep ------------------------------------------------------------------

@dataclass
class ThroatSweep:
    """Per-throat-diameter results (arrays aligned with `throat_d` [m]).

    mass_delivered [kg] over the run, mdot0 [kg/s] and p_nozzle_in0 [Pa abs] at t = 0,
    jet_energy [J] = integral of 0.5 mdot c^2 dt, choke0: which restriction chokes at t = 0.
    """

    throat_d: np.ndarray
    mass_delivered: np.ndarray
    mdot0: np.ndarray
    p_nozzle_in0: np.ndarray
    jet_energy: np.ndarray
    choke0: np.ndarray


def sweep_throat(cfg: DesignConfig, diameters, t_end: float | None = None,
                 nozzle_cd: float = DEFAULT_NOZZLE_CD) -> ThroatSweep:
    """Run the blowdown for each throat diameter [m] (nozzle count from cfg).

    Jet energy uses `nozzle.jet_state` with cfg.nozzle.ke_efficiency, so a bigger throat
    trades higher mdot for a lower nozzle inlet pressure once the hose becomes the choke.
    """
    diameters = np.asarray(diameters, dtype=float)
    out = {k: [] for k in ("m", "m0", "p0", "E", "ch")}
    for d in diameters:
        c = dataclasses.replace(cfg, nozzle=dataclasses.replace(cfg.nozzle, throat_d=float(d)))
        r = blowdown(c, t_end, nozzle_cd=nozzle_cd)
        js = jet_state(r.p_nozzle_in, r.T_nozzle_in, c.run.p_ambient, d, c.nozzle.ke_efficiency,
                       cd=nozzle_cd, count=c.nozzle.count)
        out["m"].append(r.mass_delivered[-1])
        out["m0"].append(r.mdot[0])
        out["p0"].append(r.p_nozzle_in[0])
        out["E"].append(np.trapezoid(0.5 * r.mdot * js.c**2, r.t))
        out["ch"].append(r.which_choked[0])
    return ThroatSweep(diameters, np.array(out["m"]), np.array(out["m0"]), np.array(out["p0"]),
                       np.array(out["E"]), np.array(out["ch"]))


if __name__ == "__main__":
    from .config import load_config

    cfg = load_config()
    r = blowdown(cfg)
    print("Baseline blowdown (n = %.2f, nozzle Cd %.2f)" % (cfg.tank.polytropic_n, DEFAULT_NOZZLE_CD))
    print(f"{'t s':>5} {'tank psig':>10} {'inlet psig':>11} {'T K':>6} {'mdot kg/s':>10} {'delivered kg':>13} choke")
    for tt in (0, 5, 10, 15, 20, 25, 30):
        s = r.at(tt)
        print(f"{tt:5.0f} {gas.pa_to_psig(s.p_tank):10.1f} {gas.pa_to_psig(s.p_nozzle_in):11.1f} "
              f"{s.T_tank:6.1f} {s.mdot:10.4f} {r.interp('mass_delivered', tt):13.3f} {s.which_choked}")

    print("\nPolytropic n sensitivity (30 s):")
    for n, rr in polytropic_sensitivity(cfg).items():
        print(f"  n={n:4.2f}: tank {gas.pa_to_psig(rr.p_tank[-1]):5.1f} psig, inlet "
              f"{gas.pa_to_psig(rr.p_nozzle_in[-1]):5.1f} psig, delivered {rr.mass_delivered[-1]:.3f} kg")

    sw = sweep_throat(cfg, np.array([2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 7.0]) * 1e-3)
    print("\nThroat sweep (30 s):")
    print(f"{'d mm':>5} {'m kg':>6} {'mdot0':>7} {'p_in0 psig':>11} {'E_jet kJ':>9} choke@0")
    for i, d in enumerate(sw.throat_d):
        print(f"{1e3 * d:5.1f} {sw.mass_delivered[i]:6.3f} {sw.mdot0[i]:7.4f} "
              f"{gas.pa_to_psig(sw.p_nozzle_in0[i]):11.1f} {sw.jet_energy[i] / 1e3:9.2f} {sw.choke0[i]}")

    cda = cfg.supply.restriction_cd * _area(cfg.supply.restriction_d)
    print(f"\nRestriction {1e3 * cfg.supply.restriction_d:.1f} mm Cd {cfg.supply.restriction_cd}: "
          f"{restriction_scfm(cda):.1f} SCFM at 90 psig (a 4 mm Cd 1.0 orifice: "
          f"{restriction_scfm(_area(4e-3)):.1f} SCFM)")
