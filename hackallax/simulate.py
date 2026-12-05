"""Time-domain simulation of one scored run: tank blowdown -> nozzle -> wheel -> belt -> generator.

The wheel starts from rest at t = 0 and is integrated with

    J dw/dt = T_jet(w, mdot, c) - T_gen(w) / belt_ratio - T_loss(w, ...)

where
- mdot, p and T at the nozzle come from `supply.blowdown` (the wheel does not affect the supply),
- c comes from `nozzle.jet_state`,
- T_jet is the bucket momentum torque from `wheel.wheel_torque`, multiplied by the jet capture
  fraction from `geometry` (Pelton) so slip between buckets is counted once,
- T_loss sums windage, exhaust re-entrainment, jet approach losses, bearings, belt (`losses`),
- T_gen is the placeholder generator load from the config (E = Ke rpm, I = E/(Rw+RL),
  T = Kt I + T_nl). The electronics team owns the real generator and load; swap in their model
  by passing `load_torque_fn`.

J is the wheel inertia from `structures.mass_properties` plus the generator armature reflected
through the belt. The armature inertia is unknown until measured, so it defaults to 0.

Score: electrical power into the load, 30 s average and best 1 s rolling window.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Callable

import numpy as np

from . import gas, geometry, losses, nozzle, structures, supply, wheel
from .config import DesignConfig, load_config


@dataclass
class GeneratorLoad:
    """Placeholder brushed-PM-DC generator into a resistor. Torque at the generator shaft."""
    ke_v_per_rpm: float
    kt: float
    r_winding: float
    t_noload: float
    r_load: float

    @classmethod
    def from_config(cls, cfg: DesignConfig, **overrides) -> "GeneratorLoad":
        g = cfg.generator
        kw = dict(ke_v_per_rpm=g.ke_v_per_rpm, kt=g.kt, r_winding=g.r_winding,
                  t_noload=g.t_noload, r_load=g.r_load)
        kw.update(overrides)
        return cls(**kw)

    def current(self, gen_omega: float) -> float:
        return self.ke_v_per_rpm * gas.rad_s_to_rpm(gen_omega) / (self.r_winding + self.r_load)

    def torque(self, gen_omega: float) -> float:
        if gen_omega <= 0.0:
            return 0.0
        # no-load torque ramps in over the first few rad/s so the start is not stuck
        return self.kt * self.current(gen_omega) + self.t_noload * min(1.0, gen_omega / 5.0)

    def load_power(self, gen_omega: float) -> float:
        i = self.current(gen_omega)
        return i * i * self.r_load

    def voltage(self, gen_omega: float) -> float:
        return self.current(gen_omega) * self.r_load


@dataclass
class RunResult:
    t: np.ndarray
    omega: np.ndarray            # wheel rad/s
    wheel_rpm: np.ndarray
    gen_rpm: np.ndarray
    mdot: np.ndarray
    c: np.ndarray
    p_nozzle_in_psig: np.ndarray
    jet_power: np.ndarray        # W, 0.5 mdot c^2
    wheel_shaft_power: np.ndarray  # W, bucket torque * omega
    loss_power: np.ndarray       # W, parasitic + jet-approach losses
    load_power: np.ndarray       # W, electrical power into R_L (the score)
    load_voltage: np.ndarray
    current: np.ndarray
    J: float
    duration: float
    r_pitch: float

    @property
    def average_power(self) -> float:
        """Time-average load power over the run [W]."""
        m = self.t <= self.duration + 1e-9
        return float(np.trapezoid(self.load_power[m], self.t[m]) / self.duration)

    @property
    def peak_1s(self) -> tuple[float, float]:
        """Best 1 s rolling-average load power [W] and the window start time [s]."""
        dt = self.t[1] - self.t[0]
        n = max(1, int(round(1.0 / dt)))
        csum = np.concatenate([[0.0], np.cumsum(self.load_power)])
        win = (csum[n:] - csum[:-n]) / n
        i = int(np.argmax(win))
        return float(win[i]), float(self.t[i])

    @property
    def time_to_90pct_peak_speed(self) -> float:
        target = 0.9 * self.omega.max()
        return float(self.t[np.argmax(self.omega >= target)])

    def summary(self) -> str:
        pk, tpk = self.peak_1s
        lines = [
            f"30 s average load power: {self.average_power:7.0f} W",
            f"best 1 s window:         {pk:7.0f} W (starting at {tpk:.1f} s)",
            f"peak wheel speed:        {self.wheel_rpm.max():7.0f} rpm "
            f"(90% reached at {self.time_to_90pct_peak_speed:.1f} s)",
            f"peak load voltage / current: {self.load_voltage.max():.0f} V / {self.current.max():.1f} A",
            f"rotor inertia at wheel shaft: {self.J * 1e3:.2f} g m^2",
            "",
            "   t s  tank-side psig  mdot g/s   c m/s  wheel rpm  jet W  shaft W  loss W  load W",
        ]
        for tt in (0.5, 1, 2, 5, 10, 15, 20, 25, 30):
            i = int(np.argmin(abs(self.t - tt)))
            lines.append(f"{self.t[i]:6.1f} {self.p_nozzle_in_psig[i]:15.0f} {self.mdot[i] * 1e3:9.1f} "
                         f"{self.c[i]:7.0f} {self.wheel_rpm[i]:10.0f} {self.jet_power[i]:6.0f} "
                         f"{self.wheel_shaft_power[i]:8.0f} {self.loss_power[i]:7.0f} {self.load_power[i]:7.0f}")
        return "\n".join(lines)


def build_models(cfg: DesignConfig, *, loss_overrides: dict | None = None,
                 rotor_overrides: dict | None = None):
    """Geometry, loss model and rotor design consistent with the config."""
    geom = geometry.design_from_config(cfg)
    lkw = dict(loss_overrides or {})
    if cfg.wheel.type.lower() == "pelton":
        lg = losses.LossGeometry(pitch_d=cfg.wheel.pitch_d, n_buckets=geom.z,
                                 bucket_width=cfg.wheel.bucket_width or geom.bucket_width.nom,
                                 bucket_radial=geom.bucket_length.nom,
                                 bucket_depth=geom.bucket_depth.nom,
                                 jet_d=cfg.nozzle.design_jet_d, standoff=cfg.nozzle.standoff,
                                 jet_miss_fraction=0.0)  # slip is in the wheel torque via capture
    else:
        lg = losses.LossGeometry(pitch_d=cfg.wheel.pitch_d, n_buckets=geom.z,
                                 jet_d=cfg.nozzle.design_jet_d, standoff=cfg.nozzle.standoff,
                                 jet_miss_fraction=0.0)
    lg = dataclasses.replace(lg, shroud=cfg.housing.shroud, housing_gap=cfg.housing.axial_gap)
    geom_kw = {k[5:]: lkw.pop(k) for k in list(lkw) if k.startswith("geom_")}
    if geom_kw:
        lg = dataclasses.replace(lg, **geom_kw)
    model = losses.LossModel.from_config(cfg, geom=lg, **lkw)
    rkw = dict(n_buckets=geom.z)
    rkw.update(rotor_overrides or {})
    rotor = structures.RotorDesign.from_config(cfg, **rkw)
    return geom, model, rotor


def simulate(cfg: DesignConfig | None = None, *, dt: float = 2e-3,
             generator_inertia: float = 0.0,
             load: GeneratorLoad | None = None,
             load_torque_fn: Callable[[float, float], float] | None = None,
             load_power_fn: Callable[[float, float], float] | None = None,
             loss_overrides: dict | None = None,
             rotor_overrides: dict | None = None,
             include_losses: bool = True) -> RunResult:
    """Simulate a run from rest.

    generator_inertia: armature J [kg m^2] at the generator shaft (reflected by belt_ratio^2).
    load_torque_fn(t, gen_omega) / load_power_fn(t, gen_omega): optional replacement for the
    placeholder generator (generator-shaft torque [N m] and electrical load power [W]); use these
    for the electronics team's model or a switched load schedule.
    loss_overrides: keyword overrides for losses.LossModel (e.g. bucket_cd="high", or
    geom_shroud=True, geom_housing_gap=5e-3 for LossGeometry fields).
    """
    cfg = cfg or load_config()
    geom, model, rotor = build_models(cfg, loss_overrides=loss_overrides,
                                      rotor_overrides=dict(rotor_overrides or {},
                                                           generator_inertia=generator_inertia))
    J = structures.mass_properties(rotor, cfg.material).J_total
    gen = load or GeneratorLoad.from_config(cfg)
    ratio = cfg.wheel.belt_ratio
    T_amb = cfg.tank.T0

    T_end = cfg.run.duration
    bd = supply.blowdown(cfg, t_end=T_end, n_points=int(T_end / 0.05) + 1, nozzle_cd=cfg.nozzle.cd)
    t = np.arange(0.0, T_end + dt / 2, dt)
    mdot = bd.interp("mdot", t)
    p_in = bd.interp("p_nozzle_in", t)
    T_in = bd.interp("T_nozzle_in", t)
    js = nozzle.jet_state(p_in, T_in, p_amb=cfg.run.p_ambient, throat_d=cfg.nozzle.throat_d,
                          ke_efficiency=cfg.nozzle.ke_efficiency, exit_d=cfg.nozzle.exit_d,
                          cd=cfg.nozzle.cd, count=cfg.nozzle.count)
    c = np.asarray(js.c, dtype=float)

    capture = geom.jet_capture if cfg.wheel.type.lower() == "pelton" else None
    wkw = {"capture": capture} if capture else {}

    def gen_torque(ti, w_gen):
        return load_torque_fn(ti, w_gen) if load_torque_fn else gen.torque(w_gen)

    def accel(i, w):
        w_gen = w / ratio
        Tg = gen_torque(t[i], w_gen) / ratio
        Tj = wheel.wheel_torque(w, mdot[i], c[i], cfg.wheel, **wkw)
        Tl = losses.total_loss_torque(w, model, mdot[i], c[i], Tg) if (include_losses and w > 0) else 0.0
        return (Tj - Tg - Tl) / J, Tj, Tl, Tg

    n = len(t)
    omega = np.zeros(n)
    shaft = np.zeros(n)
    loss_p = np.zeros(n)
    for i in range(n - 1):
        w = omega[i]
        # Heun (RK2) with the supply state held over the step; dt << spin-up time
        a1, Tj, Tl, _ = accel(i, w)
        a2, *_ = accel(i + 1, max(w + dt * a1, 0.0))
        omega[i + 1] = max(w + 0.5 * dt * (a1 + a2), 0.0)
        shaft[i] = Tj * w
        loss_p[i] = Tl * w
    _, Tj, Tl, _ = accel(n - 1, omega[-1])
    shaft[-1], loss_p[-1] = Tj * omega[-1], Tl * omega[-1]

    w_gen = omega / ratio
    if load_power_fn:
        p_load = np.array([load_power_fn(ti, wg) for ti, wg in zip(t, w_gen)])
        volts = np.full(n, np.nan)
        amps = np.full(n, np.nan)
    else:
        p_load = np.array([gen.load_power(wg) for wg in w_gen])
        amps = np.array([gen.current(wg) for wg in w_gen])
        volts = amps * gen.r_load

    return RunResult(t=t, omega=omega, wheel_rpm=gas.rad_s_to_rpm(omega),
                     gen_rpm=gas.rad_s_to_rpm(w_gen), mdot=mdot, c=c,
                     p_nozzle_in_psig=gas.pa_to_psig(p_in), jet_power=0.5 * mdot * c * c,
                     wheel_shaft_power=shaft, loss_power=loss_p, load_power=p_load,
                     load_voltage=volts, current=amps, J=J, duration=T_end,
                     r_pitch=cfg.wheel.pitch_d / 2)


def plot_run(res: RunResult, path: str | None = None):
    """Four-panel plot of a run; saves to `path` if given, else returns the figure."""
    import matplotlib
    if path:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(2, 2, figsize=(10, 7), sharex=True)
    ax[0, 0].plot(res.t, res.wheel_rpm)
    ax[0, 0].set_ylabel("wheel rpm")
    ax[0, 1].plot(res.t, res.jet_power, label="jet")
    ax[0, 1].plot(res.t, res.wheel_shaft_power, label="bucket shaft")
    ax[0, 1].plot(res.t, res.loss_power, label="losses")
    ax[0, 1].plot(res.t, res.load_power, label="load")
    ax[0, 1].set_ylabel("power W")
    ax[0, 1].legend()
    ax[1, 0].plot(res.t, res.p_nozzle_in_psig)
    ax[1, 0].set_ylabel("nozzle inlet psig")
    ax[1, 1].plot(res.t, res.omega * res.r_pitch / np.maximum(res.c, 1.0))
    ax[1, 1].set_ylabel("U/c")
    for a in ax[1]:
        a.set_xlabel("time s")
    fig.tight_layout()
    if path:
        fig.savefig(path, dpi=120)
        plt.close(fig)
    return fig


if __name__ == "__main__":
    res = simulate()
    print(res.summary())
