"""Brushed DC generator model and gear-ratio matching.

Seen from the wheel through a step-down ratio N (wheel rpm / generator rpm),
a brushed DC machine with back-EMF constant Ke (V s/rad) and winding
resistance Rw feeding a resistive load RL is viscous drag:

    b = Ke^2 / (N^2 (Rw + RL))     [N m s, at the wheel]

So the belt/gear ratio only fixes the target b. Which ratio works depends on
the real motor's Ke and Rw. Brush drop and iron loss are ignored.

The example motors below are typical catalogue-class values, not measured.
Every one is marked verified = False. Replace them with an open-circuit
voltage at a known rpm (gives Ke) and a winding resistance reading.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

RPM = 2 * np.pi / 60


@dataclass
class DCMachine:
    name: str
    ke_v_per_krpm: float
    rw_ohm: float
    max_rpm: float
    max_voltage: float
    max_current: float
    verified: bool = False

    @property
    def ke(self) -> float:
        """V s/rad."""
        return self.ke_v_per_krpm / (1000 * RPM)

    def viscous_b(self, ratio: float, load_ohm: float) -> float:
        """Drag coefficient seen at the wheel, N m s."""
        return self.ke ** 2 / (ratio ** 2 * (self.rw_ohm + load_ohm))

    def load_for_b(self, ratio: float, b_target: float) -> float:
        """Load resistance that gives b_target at the wheel (may be negative,
        meaning the ratio is not reachable with this motor)."""
        return self.ke ** 2 / (ratio ** 2 * b_target) - self.rw_ohm

    def operating_point(self, wheel_rpm: float, ratio: float,
                        load_ohm: float) -> dict:
        gen_rpm = wheel_rpm / ratio
        emf = self.ke * gen_rpm * RPM
        i = emf / (self.rw_ohm + load_ohm)
        v = i * load_ohm
        p_load = v * i
        p_shaft = emf * i
        return {
            "gen_rpm": gen_rpm,
            "emf_V": emf,
            "voltage_V": v,
            "current_A": i,
            "p_load_W": p_load,
            "p_shaft_W": p_shaft,
            "efficiency": p_load / p_shaft if p_shaft > 0 else 0.0,
            "within_limits": (gen_rpm <= self.max_rpm and v <= self.max_voltage
                              and i <= self.max_current),
        }

    def ratio_window(self, b_target: float, wheel_rpm: float,
                     min_efficiency: float = 0.90,
                     ratios=None) -> tuple[float, float] | None:
        """Range of ratios where a positive load gives b_target, the
        electrical efficiency is at least min_efficiency, and rpm, voltage and
        current are inside the motor limits. None if no ratio works."""
        if ratios is None:
            ratios = np.arange(0.5, 10.0001, 0.01)
        ok = []
        for n in ratios:
            rl = self.load_for_b(n, b_target)
            if rl <= 0:
                continue
            op = self.operating_point(wheel_rpm, n, rl)
            if op["within_limits"] and op["efficiency"] >= min_efficiency:
                ok.append(n)
        if not ok:
            return None
        return float(min(ok)), float(max(ok))


def target_b(shaft_power_w: float = 822.0, wheel_rpm: float = 8700.0) -> float:
    """b that absorbs shaft_power at wheel_rpm. The defaults are the 5:1 belt
    best-1 s point (740 W / 0.9)."""
    w = wheel_rpm * RPM
    return shaft_power_w / w ** 2


# Example motors. Typical values for the class, not measured.
EXAMPLES = {
    "treadmill": DCMachine("treadmill-class 90-130 VDC PM motor (example)",
                           ke_v_per_krpm=26.0, rw_ohm=1.5, max_rpm=6700,
                           max_voltage=180, max_current=15),
    "scooter_24v": DCMachine("24 V scooter motor (example)",
                             ke_v_per_krpm=8.0, rw_ohm=0.3, max_rpm=3500,
                             max_voltage=36, max_current=30),
    "hobby_12v": DCMachine("12 V hobby motor (example)",
                           ke_v_per_krpm=1.5, rw_ohm=0.5, max_rpm=12000,
                           max_voltage=18, max_current=10),
}


def placeholder_from_b(ratio: float = 5.0, load_ohm: float = 20.0,
                       rw_ohm: float = 1.0, b: float | None = None) -> DCMachine:
    """A machine that reproduces b at the given ratio and load, for comparing
    with simulate's placeholder. Rw = 1 ohm is a guess."""
    if b is None:
        b = target_b()
    ke = np.sqrt(b * ratio ** 2 * (rw_ohm + load_ohm))
    return DCMachine("placeholder (inferred from b)",
                     ke_v_per_krpm=ke * 1000 * RPM, rw_ohm=rw_ohm,
                     max_rpm=1e9, max_voltage=1e9, max_current=1e9)


def make_load_fns(machine: DCMachine, ratio: float, load_ohm: float,
                  mesh_loss_fraction: float = 0.0):
    """Return (load_torque_fn, load_power_fn), both functions of wheel speed
    in rad/s. Torque is the drag at the wheel including the mesh loss as a
    constant fraction of transmitted power. Power is electrical power into
    the load. Check simulate's expected signature before wiring these in."""
    f = mesh_loss_fraction
    R = machine.rw_ohm + load_ohm

    def current(omega_wheel):
        return machine.ke * (np.asarray(omega_wheel) / ratio) / R

    def load_torque_fn(omega_wheel):
        t_gen = machine.ke * current(omega_wheel)
        return t_gen / ratio / (1 - f)

    def load_power_fn(omega_wheel):
        return current(omega_wheel) ** 2 * load_ohm

    return load_torque_fn, load_power_fn


def from_toml(section: dict) -> DCMachine:
    """Build from a [generator] table in baseline.toml."""
    return DCMachine(
        name=section.get("name", "generator"),
        ke_v_per_krpm=float(section["ke_v_per_krpm"]),
        rw_ohm=float(section["rw_ohm"]),
        max_rpm=float(section["max_rpm"]),
        max_voltage=float(section["max_voltage"]),
        max_current=float(section["max_current"]),
        verified=bool(section.get("verified", False)),
    )


if __name__ == "__main__":
    b = target_b()
    print(f"target b = {b:.3e} N m s (822 W shaft at 8,700 rpm)")
    for key, m in EXAMPLES.items():
        print(f"\n{m.name}: window {m.ratio_window(b, 8700)}")
    m = EXAMPLES["treadmill"]
    for n in (1.67, 1.7, 5.0):
        rl = m.load_for_b(n, b)
        print(f"\ntreadmill at {n}:1, RL {rl:.2f} ohm")
        for k, v in m.operating_point(8700, n, rl).items():
            print(f"  {k:12s} {v:.3f}" if isinstance(v, float) else f"  {k:12s} {v}")
