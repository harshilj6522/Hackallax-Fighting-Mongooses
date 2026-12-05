"""Generator and load selection: which dyno motor, which load bank wiring, and the electrical checks.

This module does not change the design in `baseline.toml`. It runs `simulate.simulate` with each
dyno motor in place of the placeholder generator, for every wiring of the load bank, and checks:

- motor current against its continuous rating
- motor speed against its rated speed (plus an optional overspeed allowance)
- wheel speed against the burst estimate from `structures.check_rotor`, divided by a margin
- power in each resistor against its rating

A wiring is chosen only if it also passes with low bucket windage, because less drag lets the
wheel and generator run faster than the nominal model says. The run with the load opened
part way through shows how fast the wheel reaches its burst margin with no electrical brake.

Generator model (same as the placeholder): E = Ke rpm, I = E / (Rw + RL), T = Kt I + T_noload.
Motor data are from the challenge spec. Armature inertias are estimates, marked below.

    python -m hackallax.electronics                     # ratio from the config
    python -m hackallax.electronics --ratio 4           # override the drive ratio
    python -m hackallax.electronics --bank 1:6,10:4     # load bank as ohm:count pairs
    python -m hackallax.electronics --sweep             # power against R for several ratios, saves a plot
    python -m hackallax.electronics --brake             # stopping the wheel with the generator after a run
"""
from __future__ import annotations

import argparse
import dataclasses
import itertools
import math
from dataclasses import dataclass

from . import structures
from .config import DesignConfig, load_config
from .simulate import GeneratorLoad, simulate


@dataclass(frozen=True)
class Motor:
    name: str
    ke_v_per_rpm: float
    kt: float                 # N m/A
    r_winding: float          # ohm
    t_noload: float           # N m
    i_max: float              # A, max continuous
    rpm_rated: float
    p_rated: float            # W
    j_armature: float         # kg m^2, estimate (not from a datasheet)


MOTORS = (
    Motor("Pittman 12 V (14203S010)", 0.00342, 0.0327, 0.37, 0.011, 4.5, 3000, 46, 1e-5),
    Motor("Pittman 24 V (14203S009)", 0.00685, 0.0654, 1.38, 0.011, 2.8, 2950, 46, 1e-5),
    Motor("Baldor 1 hp (CDP3450)", 0.0333, 0.318, 0.425, 0.22, 9.7, 2500, 746, 3e-3),
    Motor("Baldor 2 hp (CDP3590)", 0.0715, 0.682, 0.494, 0.48, 10.0, 2500, 1492, 5e-3),
)

DEFAULT_BANK = {1.0: 6, 10.0: 4}    # ohm: count, as given by the organizers on 2026-12-05
RESISTOR_RATING_W = 1000.0


@dataclass(frozen=True)
class Group:
    """k identical resistors of value r0, wired as `series` in series x `parallel` branches."""
    r0: float
    series: int
    parallel: int

    @property
    def count(self) -> int:
        return self.series * self.parallel

    @property
    def resistance(self) -> float:
        return self.series * self.r0 / self.parallel

    def power_per_resistor(self, current: float) -> float:
        return (current / self.parallel) ** 2 * self.r0

    def label(self) -> str:
        if self.parallel == 1:
            return f"{self.count} x {self.r0:g} ohm in series" if self.count > 1 else f"1 x {self.r0:g} ohm"
        if self.series == 1:
            return f"{self.count} x {self.r0:g} ohm in parallel"
        return f"{self.count} x {self.r0:g} ohm ({self.series} series x {self.parallel} parallel)"


@dataclass(frozen=True)
class Wiring:
    """Groups wired in series."""
    groups: tuple[Group, ...]

    @property
    def resistance(self) -> float:
        return sum(g.resistance for g in self.groups)

    def worst_resistor_power(self, current: float) -> float:
        return max(g.power_per_resistor(current) for g in self.groups)

    @property
    def single_path(self) -> bool:
        """True if one open connection anywhere opens the whole load."""
        return all(g.parallel == 1 for g in self.groups)

    def label(self) -> str:
        return " + ".join(g.label() for g in self.groups)


def parse_bank(text: str) -> dict[float, int]:
    out = {}
    for part in text.split(","):
        r, n = part.split(":")
        out[float(r)] = int(n)
    return out


def enumerate_wirings(bank: dict[float, int] = DEFAULT_BANK, r_min: float = 0.0, r_max: float = math.inf,
                      resolution: float = 0.0) -> list[Wiring]:
    """Every series string of per-value groups (each group an a-series x b-parallel grid).

    With resolution > 0, keeps one wiring per resolution step of total resistance: the one with
    the lowest worst-case resistor power, then the fewest resistors.
    """
    per_value = []
    for r0, n in sorted(bank.items()):
        opts: list[Group | None] = [None]
        for k in range(1, n + 1):
            for a in range(1, k + 1):
                if k % a == 0:
                    opts.append(Group(r0, a, k // a))
        per_value.append(opts)
    found: dict[float, Wiring] = {}
    for combo in itertools.product(*per_value):
        groups = tuple(g for g in combo if g is not None)
        if not groups:
            continue
        w = Wiring(groups)
        r = round(w.resistance, 6)
        if not (r_min <= r <= r_max):
            continue
        key = round(r / resolution) if resolution > 0 else r
        old = found.get(key)
        if old is None or _wiring_rank(w) < _wiring_rank(old):
            found[key] = w
    return sorted(found.values(), key=lambda w: w.resistance)


def _wiring_rank(w: Wiring) -> tuple:
    return (w.worst_resistor_power(1.0), sum(g.count for g in w.groups))


def with_ratio(cfg: DesignConfig, ratio: float) -> DesignConfig:
    return dataclasses.replace(cfg, wheel=dataclasses.replace(cfg.wheel, belt_ratio=ratio))


def burst_rpm(cfg: DesignConfig) -> float:
    """Wheel burst speed estimate from the structural model (conditioned material)."""
    rep = structures.check_rotor(structures.RotorDesign.from_config(cfg), cfg.material, 8000.0)
    return float(rep.info["burst speed estimate [rpm]"])


def run(cfg: DesignConfig, motor: Motor, r_load: float, *, windage: str = "nominal", dt: float = 1e-2,
        open_at: float | None = None):
    """One simulated run with this motor and load. open_at disconnects the load at that time [s]."""
    gen = GeneratorLoad(ke_v_per_rpm=motor.ke_v_per_rpm, kt=motor.kt, r_winding=motor.r_winding,
                        t_noload=motor.t_noload, r_load=r_load)
    kw = dict(dt=dt, load=gen, generator_inertia=motor.j_armature, loss_overrides=dict(bucket_cd=windage))
    if open_at is not None:
        kw["load_torque_fn"] = lambda t, w: 0.0 if t >= open_at else gen.torque(w)
        kw["load_power_fn"] = lambda t, w: 0.0 if t >= open_at else gen.load_power(w)
    return simulate(cfg, **kw)


@dataclass
class Point:
    wiring: Wiring
    average: float
    peak: float
    i_max: float
    v_max: float
    motor_rpm: float
    wheel_rpm: float
    resistor_w: float
    failures: list[str]

    @property
    def ok(self) -> bool:
        return not self.failures


@dataclass
class Limits:
    wheel_rpm: float
    overspeed: float = 0.0       # fraction allowed above motor rated speed
    resistor_w: float = RESISTOR_RATING_W


def evaluate(cfg: DesignConfig, motor: Motor, wiring: Wiring, lim: Limits, windage: str = "nominal") -> Point:
    r = run(cfg, motor, wiring.resistance, windage=windage)
    i = float(r.current.max())
    p = Point(wiring, r.average_power, r.peak_1s[0], i, float(r.load_voltage.max()),
              float(r.gen_rpm.max()), float(r.wheel_rpm.max()), wiring.worst_resistor_power(i), [])
    if i > motor.i_max:
        p.failures.append(f"current {i:.1f} A > {motor.i_max:g} A")
    rpm_lim = motor.rpm_rated * (1 + lim.overspeed)
    if p.motor_rpm > rpm_lim:
        p.failures.append(f"motor {p.motor_rpm:.0f} rpm > {rpm_lim:.0f} rpm")
    if p.wheel_rpm > lim.wheel_rpm:
        p.failures.append(f"wheel {p.wheel_rpm:.0f} rpm > {lim.wheel_rpm:.0f} rpm")
    if p.resistor_w > lim.resistor_w:
        p.failures.append(f"resistor {p.resistor_w:.0f} W > {lim.resistor_w:.0f} W")
    return p


@dataclass
class MotorResult:
    motor: Motor
    status: str                  # "usable", "marginal" or "rejected"
    best_nominal: Point | None
    best_robust: Point | None
    robust_low_windage: Point | None
    closest_fail: Point | None


def screen_motor(cfg: DesignConfig, motor: Motor, wirings: list[Wiring], lim: Limits,
                 coarse_below_w: float = 100.0) -> MotorResult:
    """Sweep every wiring at nominal windage, then pick the best one that also passes at low windage.

    Motors rated under coarse_below_w get a coarse sweep; they cannot absorb the wheel's power.
    """
    ws = wirings[::8] if motor.p_rated < coarse_below_w else wirings
    passing, closest = [], None
    for w in ws:
        p = evaluate(cfg, motor, w, lim)
        if p.ok:
            passing.append(p)
        elif closest is None or len(p.failures) < len(closest.failures):
            closest = p
    best_nom = max(passing, key=lambda p: p.average, default=None)
    best_rob = rob_low = None
    for p in sorted(passing, key=lambda p: -p.average):
        low = evaluate(cfg, motor, p.wiring, lim, windage="low")
        if low.ok:
            best_rob, rob_low = p, low
            break
    status = "usable" if best_rob else ("marginal" if best_nom else "rejected")
    return MotorResult(motor, status, best_nom, best_rob, rob_low, closest)


def runaway(cfg: DesignConfig, motor: Motor, r_load: float, open_at: float, wheel_limit: float) -> dict:
    """Load opens at open_at with low windage: peak speeds, open-circuit voltage, time to wheel_limit."""
    r = run(cfg, motor, r_load, windage="low", dt=5e-3, open_at=open_at)
    after = r.t >= open_at
    cross = [t for t, w, a in zip(r.t, r.wheel_rpm, after) if a and w >= wheel_limit]
    return dict(wheel_rpm=float(r.wheel_rpm.max()), motor_rpm=float(r.gen_rpm.max()),
                v_open=motor.ke_v_per_rpm * float(r.gen_rpm.max()),
                t_to_limit=(cross[0] - open_at) if cross else None)


def awg_for(current: float) -> int:
    """Smallest copper AWG for chassis wiring at this current (conservative table)."""
    for awg, amps in ((18, 7), (16, 10), (14, 15), (12, 20), (10, 30)):
        if amps >= current:
            return awg
    return 8


def report(cfg: DesignConfig, results: list[MotorResult], lim: Limits, burst: float, run_info: dict | None,
           bank: dict[float, int]) -> str:
    L = []
    bank_txt = ", ".join(f"{n} x {r:g} ohm" for r, n in sorted(bank.items()))
    L.append(f"Drive ratio {cfg.wheel.belt_ratio:g}:1, load bank {bank_txt}")
    L.append(f"Wheel burst estimate {burst:.0f} rpm (structures), limit used {lim.wheel_rpm:.0f} rpm")
    L.append("")
    L.append("Motor screening")
    for res in results:
        m = res.motor
        L.append(f"  {m.name}: {res.status}")
        brake_w = m.kt * m.i_max * m.rpm_rated * 2 * math.pi / 60
        L.append(f"    max brake power Kt x Imax x rated speed = {brake_w:.0f} W, max torque {m.kt * m.i_max:.2f} N m")
        if res.status == "rejected" and res.closest_fail:
            c = res.closest_fail
            L.append(f"    no wiring passes; closest {c.wiring.resistance:.2f} ohm fails: {'; '.join(c.failures)}")
        if res.best_nominal:
            b = res.best_nominal
            L.append(f"    best nominal {b.wiring.resistance:.2f} ohm: {b.average:.0f} W avg, {b.peak:.0f} W best 1 s, "
                     f"{b.i_max:.1f} A, {b.motor_rpm:.0f} rpm motor, {b.wheel_rpm:.0f} rpm wheel")
        if res.status == "marginal":
            L.append("    no wiring that passes at nominal windage also passes at low windage")
    usable = [r for r in results if r.best_robust]
    if not usable:
        L.append("")
        L.append("No motor passes at low windage. Check the inputs or allow some overspeed (--overspeed).")
        return "\n".join(L)
    sel = max(usable, key=lambda r: r.best_robust.average)
    b, low = sel.best_robust, sel.robust_low_windage
    L.append("")
    L.append("Selected")
    L.append(f"  motor     {sel.motor.name}")
    L.append(f"  load      {b.wiring.resistance:.2f} ohm = {b.wiring.label()}")
    L.append(f"  nominal   {b.average:.0f} W avg, {b.peak:.0f} W best 1 s, {b.i_max:.2f} A, {b.v_max:.0f} V, "
             f"motor {b.motor_rpm:.0f} rpm, wheel {b.wheel_rpm:.0f} rpm")
    L.append(f"  low windage {low.average:.0f} W avg, {low.i_max:.2f} A, motor {low.motor_rpm:.0f} rpm, wheel {low.wheel_rpm:.0f} rpm")
    for g in b.wiring.groups:
        L.append(f"  {g.label()}: {b.i_max / g.parallel:.2f} A and {g.power_per_resistor(b.i_max):.0f} W per resistor "
                 f"(rating {lim.resistor_w:.0f} W)")
    if b.wiring.single_path:
        L.append("  single path: one open connection removes the whole load")
    L.append("")
    L.append("Nearby settings for test day (nominal power; limits checked at nominal and low windage)")
    for p in sorted(sel.__dict__.get("_nearby", []), key=lambda p: p.wiring.resistance):
        L.append(f"  {p.wiring.resistance:6.2f} ohm  {p.average:4.0f} W avg  {p.i_max:4.1f} A  motor {p.motor_rpm:4.0f} rpm  "
                 f"{'ok' if p.ok else '; '.join(p.failures)}  [{p.wiring.label()}]")
    L.append("")
    L.append("Circuit")
    L.append(f"  wire      {awg_for(1.25 * sel.motor.i_max)} AWG or heavier (1.25 x motor limit)")
    if run_info:
        L.append(f"  load opens at {run_info['open_at']:g} s, low windage: wheel peaks {run_info['wheel_rpm']:.0f} rpm, "
                 f"motor {run_info['motor_rpm']:.0f} rpm, open-circuit {run_info['v_open']:.0f} V")
        if run_info["t_to_limit"] is not None:
            L.append(f"  the wheel passes {lim.wheel_rpm:.0f} rpm {run_info['t_to_limit']:.1f} s after the load opens")
        L.append(f"  rate connectors, probes and insulation for at least {max(2 * run_info['v_open'], 300):.0f} V DC")
    return "\n".join(L)


def select(cfg: DesignConfig | None = None, *, ratio: float | None = None, bank: dict[float, int] | None = None,
           burst_margin: float = 1.5, overspeed: float = 0.0, resolution: float = 0.5, verbose: bool = True):
    cfg = cfg or load_config()
    if ratio is not None:
        cfg = with_ratio(cfg, ratio)
    bank = bank or DEFAULT_BANK
    burst = burst_rpm(cfg)
    lim = Limits(wheel_rpm=burst / burst_margin, overspeed=overspeed)
    wirings = enumerate_wirings(bank, r_min=0.1, resolution=resolution)
    results = []
    for m in MOTORS:
        if verbose:
            print(f"  sweeping {m.name} ...", flush=True)
        results.append(screen_motor(cfg, m, wirings, lim))
    usable = [r for r in results if r.best_robust]
    run_info = None
    if usable:
        sel = max(usable, key=lambda r: r.best_robust.average)
        r0 = sel.best_robust.wiring.resistance
        near = [w for w in wirings if 0.75 * r0 <= w.resistance <= 1.25 * r0]
        nearby = []
        for w in near:
            p = evaluate(cfg, sel.motor, w, lim)
            p.failures += ["low windage: " + f for f in evaluate(cfg, sel.motor, w, lim, windage="low").failures]
            nearby.append(p)
        sel.__dict__["_nearby"] = nearby
        run_info = dict(open_at=5.0, **runaway(cfg, sel.motor, r0, 5.0, lim.wheel_rpm))
    return cfg, results, lim, burst, run_info, bank


# --------------------------------------------------------------------------------------
# Resistance sweep across drive ratios
# --------------------------------------------------------------------------------------
SWEEP_RATIOS = (4.0, 5.0, 6.0, 6.5)
SWEEP_OHMS = (1.0, 2.0, 3.0, 5.0, 7.5, 10.0, 12.5, 15.0, 20.0, 25.0, 30.0, 40.0, 50.0)


def resistance_sweep(cfg: DesignConfig | None = None, motor: Motor = MOTORS[-1], ratios=SWEEP_RATIOS,
                     ohms=SWEEP_OHMS, burst_margin: float = 1.5) -> list[dict]:
    """30 s average and best 1 s against load resistance for each drive ratio.

    Each point is also run at low windage; `ok` is True only if both runs stay inside the limits.
    """
    base = cfg or load_config()
    rows = []
    for n in ratios:
        c = with_ratio(base, n)
        lim = Limits(wheel_rpm=burst_rpm(c) / burst_margin)
        for r in ohms:
            w = Wiring((Group(r, 1, 1),))
            p = evaluate(c, motor, w, lim)
            q = evaluate(c, motor, w, lim, windage="low")
            rows.append(dict(ratio=n, ohm=r, average=p.average, peak=p.peak, current=p.i_max,
                             motor_rpm=p.motor_rpm, wheel_rpm=p.wheel_rpm, low_average=q.average,
                             low_motor_rpm=q.motor_rpm, low_wheel_rpm=q.wheel_rpm,
                             failures=p.failures + ["low windage: " + f for f in q.failures],
                             ok=p.ok and q.ok))
    return rows


def plot_resistance_sweep(rows: list[dict], path: str, motor_name: str = MOTORS[-1].name):
    """Two panels: 30 s average and peak current against R, one line per ratio. Hollow markers fail a limit."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    for n in sorted({r["ratio"] for r in rows}):
        rs = [r for r in rows if r["ratio"] == n]
        x = [r["ohm"] for r in rs]
        line, = ax[0].plot(x, [r["average"] for r in rs], label=f"{n:g}:1")
        ax[1].plot(x, [r["current"] for r in rs], color=line.get_color(), label=f"{n:g}:1")
        for r in rs:
            face = line.get_color() if r["ok"] else "white"
            ax[0].plot(r["ohm"], r["average"], "o", color=line.get_color(), mfc=face, ms=5)
            ax[1].plot(r["ohm"], r["current"], "o", color=line.get_color(), mfc=face, ms=5)
    for a in ax:
        a.set_xscale("log")
        a.set_xticks([1, 2, 5, 10, 20, 50])
        a.set_xticklabels(["1", "2", "5", "10", "20", "50"])
        a.set_xlabel("load resistance [ohm]")
        a.axvline(10, color="0.6", lw=0.8, ls=":")
        a.grid(alpha=0.3)
    ax[0].set_ylabel("30 s average load power [W]")
    ax[1].set_ylabel("peak current [A]")
    ax[1].axhline(10, color="tab:red", lw=1, ls="--", label="2 hp limit 10 A")
    ax[0].legend(title="drive ratio")
    ax[1].legend()
    fig.suptitle(f"{motor_name}: filled = inside all limits at nominal and low windage, hollow = fails one")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


# --------------------------------------------------------------------------------------
# Stopping the wheel with the generator (dynamic braking)
# --------------------------------------------------------------------------------------
def dynamic_brake(motor: Motor, ratio: float, wheel_rpm: float, r_load: float,
                  j_wheel: float | None = None, cfg: DesignConfig | None = None) -> dict:
    """Air off, load left connected: the generator alone slows the wheel.

    With no air the only torques are the generator drag b * w (b = Kt Ke / (N^2 (Rw + RL)) at the
    wheel), its no-load torque and windage. Ignoring the last two gives an exponential decay with
    time constant tau = J / b, so this is an upper bound on the stopping time.
    """
    if j_wheel is None:
        c = cfg or load_config()
        rotor = structures.RotorDesign.from_config(c)
        j_wheel = structures.mass_properties(rotor, c.material).J_wheel
    J = j_wheel + motor.j_armature / ratio ** 2
    ke_si = motor.ke_v_per_rpm * 60 / (2 * math.pi)
    R = motor.r_winding + r_load
    b = motor.kt * ke_si / (ratio ** 2 * R)
    tau = J / b
    w0 = wheel_rpm * 2 * math.pi / 60
    emf0 = motor.ke_v_per_rpm * wheel_rpm / ratio
    i0 = emf0 / R
    return dict(J=J, tau_s=tau, t_to_10pct_s=tau * math.log(10), t_to_1000rpm_s=tau * math.log(max(wheel_rpm / 1000, 1)),
                current0_A=i0, emf0_V=emf0, energy_J=0.5 * J * w0 ** 2,
                over_current=i0 > motor.i_max, energy_in_load_J=0.5 * J * w0 ** 2 * r_load / R)


def to_dc_machine(motor: Motor):
    """The same motor as a `generator.DCMachine`, for the gear-matching tools in generator.py."""
    from .generator import DCMachine
    return DCMachine(name=motor.name, ke_v_per_krpm=motor.ke_v_per_rpm * 1000, rw_ohm=motor.r_winding,
                     max_rpm=motor.rpm_rated, max_voltage=motor.ke_v_per_rpm * motor.rpm_rated,
                     max_current=motor.i_max, verified=False)


def main(argv=None):
    p = argparse.ArgumentParser(description="Select the dyno motor and load bank wiring.")
    p.add_argument("--ratio", type=float, help="drive ratio, wheel rpm / generator rpm (default: config)")
    p.add_argument("--bank", type=parse_bank, help="load bank as ohm:count pairs, e.g. 1:6,10:4")
    p.add_argument("--burst-margin", type=float, default=1.5, help="wheel speed limit = burst estimate / this")
    p.add_argument("--overspeed", type=float, default=0.0, help="allowed motor overspeed fraction, e.g. 0.1")
    p.add_argument("--resolution", type=float, default=0.5, help="ohm step when thinning the wiring list")
    p.add_argument("--sweep", action="store_true", help="single-resistor sweep over several ratios, with a plot")
    p.add_argument("--plot", default="docs/electronics_r_sweep.png", help="where --sweep saves its plot")
    p.add_argument("--brake", action="store_true", help="stopping time and current with the generator as a brake")
    a = p.parse_args(argv)
    if a.sweep:
        rows = resistance_sweep()
        print(f"{'ratio':>6} {'ohm':>6} {'avg W':>6} {'1 s W':>6} {'A':>5} {'motor':>6} {'wheel':>6}  limits")
        for r in rows:
            print(f"{r['ratio']:6g} {r['ohm']:6g} {r['average']:6.0f} {r['peak']:6.0f} {r['current']:5.1f} "
                  f"{r['motor_rpm']:6.0f} {r['wheel_rpm']:6.0f}  {'ok' if r['ok'] else '; '.join(r['failures'])}")
        plot_resistance_sweep(rows, a.plot)
        print("saved", a.plot)
        return
    if a.brake:
        m = MOTORS[-1]
        ratio = a.ratio or load_config().wheel.belt_ratio
        print(f"{m.name}, {ratio:g}:1, braking from 8,000 rpm at the wheel, air off, windage ignored")
        for r in (1.0, 2.0, 5.0, 10.0, 20.0, 30.0):
            d = dynamic_brake(m, ratio, 8000.0, r)
            print(f"  {r:5g} ohm: tau {d['tau_s']:.2f} s, to 10 % speed {d['t_to_10pct_s']:.1f} s, "
                  f"first current {d['current0_A']:.1f} A{' (over the motor limit)' if d['over_current'] else ''}, "
                  f"{d['energy_in_load_J']:.0f} J into the load")
        return
    out = select(ratio=a.ratio, bank=a.bank, burst_margin=a.burst_margin, overspeed=a.overspeed,
                 resolution=a.resolution)
    print()
    print(report(*out))


if __name__ == "__main__":
    main()
