"""Spur gear pair sizing for the laser-cut aluminum drive.

The drive is a step-down: the pinion bolts to the wheel hub and the gear sits
on the generator shaft, so ratio = wheel rpm / generator rpm = z_gear / z_pinion.

Gears are stacks of 1/8 in (3.175 mm) laser-cut aluminum plates, module 2,
20 deg pressure angle. Checks:

- Lewis bending with the Barth "cast" velocity factor Kv = (3.05 + V) / 3.05
  (conservative; laser-cut flanks are closer to cast than to cut gears).
- Hertz contact stress (Shigley form) with the same Kv.
- Mesh loss from Buckingham's sliding-loss formula. The friction coefficient
  0.17 is a guess for greased aluminum on aluminum, not a measurement.

Allowable bending stress defaults to 96.5 MPa, the 6061-T6 fatigue strength
(14 ksi). The plate alloy is not confirmed (verified = false).

numpy only, SI units inside except where a name says mm.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

PLATE_MM = 3.175  # 1/8 in sheet

# Lewis form factor Y, 20 deg full-depth teeth (Shigley table 14-2)
_LEWIS_Z = np.array([12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 24, 26, 28,
                     30, 34, 38, 43, 50, 60, 75, 100, 150, 300, 400])
_LEWIS_Y = np.array([0.245, 0.261, 0.277, 0.290, 0.296, 0.303, 0.309, 0.314,
                     0.322, 0.328, 0.331, 0.337, 0.346, 0.353, 0.359, 0.371,
                     0.384, 0.397, 0.409, 0.422, 0.435, 0.447, 0.460, 0.472,
                     0.480])


def lewis_y(z: int) -> float:
    """Lewis form factor, linearly interpolated in tooth count."""
    if z < 12:
        raise ValueError("fewer than 12 teeth undercuts at 20 deg")
    return float(np.interp(z, _LEWIS_Z, _LEWIS_Y))


def barth_kv_cast(v_pitch: float) -> float:
    """Barth velocity factor for cast-profile teeth, V in m/s."""
    return (3.05 + v_pitch) / 3.05


@dataclass
class Aluminum:
    name: str = "6061-T6 (assumed)"
    E: float = 69e9
    nu: float = 0.33
    yield_strength: float = 276e6
    bending_allowable: float = 96.5e6  # fatigue strength, 5e8 cycles
    verified: bool = False


@dataclass
class GearPair:
    z_pinion: int
    z_gear: int
    module_mm: float = 2.0
    pressure_angle_deg: float = 20.0
    plates_pinion: int = 3
    plates_gear: int = 3
    plate_mm: float = PLATE_MM
    friction: float = 0.17  # guess, greased Al on Al
    material: Aluminum = None

    def __post_init__(self):
        if self.material is None:
            self.material = Aluminum()

    # geometry, mm
    @property
    def ratio(self) -> float:
        """wheel rpm / generator rpm."""
        return self.z_gear / self.z_pinion

    @property
    def phi(self) -> float:
        return np.radians(self.pressure_angle_deg)

    def pitch_dia_mm(self, z: int) -> float:
        return self.module_mm * z

    def outside_dia_mm(self, z: int) -> float:
        return self.module_mm * (z + 2)

    def root_dia_mm(self, z: int) -> float:
        return self.module_mm * (z - 2.5)

    @property
    def center_distance_mm(self) -> float:
        return self.module_mm * (self.z_pinion + self.z_gear) / 2

    @property
    def face_mm(self) -> float:
        """Narrower of the two stacks carries the load."""
        return min(self.plates_pinion, self.plates_gear) * self.plate_mm

    def contact_ratio(self) -> float:
        m, phi = self.module_mm, self.phi
        r1, r2 = m * self.z_pinion / 2, m * self.z_gear / 2
        rb1, rb2 = r1 * np.cos(phi), r2 * np.cos(phi)
        a = self.center_distance_mm
        L = (np.sqrt((r1 + m) ** 2 - rb1 ** 2) + np.sqrt((r2 + m) ** 2 - rb2 ** 2)
             - a * np.sin(phi))
        return float(L / (np.pi * m * np.cos(phi)))

    # loads, SI
    def tangential_force(self, power_w: float, wheel_rpm: float) -> float:
        omega = wheel_rpm * 2 * np.pi / 60
        torque = power_w / omega
        return torque / (self.pitch_dia_mm(self.z_pinion) / 2e3)

    def bearing_load(self, power_w: float, wheel_rpm: float) -> float:
        """Total tooth force on the wheel bearings, N."""
        return self.tangential_force(power_w, wheel_rpm) / np.cos(self.phi)

    def pitch_velocity(self, wheel_rpm: float) -> float:
        return wheel_rpm * 2 * np.pi / 60 * self.pitch_dia_mm(self.z_pinion) / 2e3

    def bending_stress(self, power_w: float, wheel_rpm: float,
                       pinion: bool = True) -> float:
        """Lewis stress with Barth cast Kv, Pa."""
        Ft = self.tangential_force(power_w, wheel_rpm)
        Kv = barth_kv_cast(self.pitch_velocity(wheel_rpm))
        z = self.z_pinion if pinion else self.z_gear
        plates = self.plates_pinion if pinion else self.plates_gear
        F = plates * self.plate_mm / 1e3
        return Kv * Ft / (F * self.module_mm / 1e3 * lewis_y(z))

    def bending_margin(self, power_w: float, wheel_rpm: float,
                       pinion: bool = True) -> float:
        """allowable / stress - 1."""
        s = self.bending_stress(power_w, wheel_rpm, pinion)
        return self.material.bending_allowable / s - 1

    def contact_stress(self, power_w: float, wheel_rpm: float) -> float:
        """Hertz contact stress with Barth cast Kv, Pa (Shigley 14-14)."""
        E, nu = self.material.E, self.material.nu
        Cp = np.sqrt(1 / (np.pi * 2 * (1 - nu ** 2) / E))
        Ft = self.tangential_force(power_w, wheel_rpm)
        Kv = barth_kv_cast(self.pitch_velocity(wheel_rpm))
        F = self.face_mm / 1e3
        r1 = self.pitch_dia_mm(self.z_pinion) / 2e3 * np.sin(self.phi)
        r2 = self.pitch_dia_mm(self.z_gear) / 2e3 * np.sin(self.phi)
        return float(Cp * np.sqrt(Kv * Ft / (F * np.cos(self.phi))
                                  * (1 / r1 + 1 / r2)))

    def mesh_loss_fraction(self) -> float:
        """Buckingham sliding loss as a fraction of transmitted power."""
        m, phi, i = self.module_mm, self.phi, self.ratio
        R, r = m * self.z_gear / 2, m * self.z_pinion / 2
        Hs = (i + 1) * (np.sqrt(((R + m) / R) ** 2 - np.cos(phi) ** 2) - np.sin(phi))
        Ht = (i + 1) / i * (np.sqrt(((r + m) / r) ** 2 - np.cos(phi) ** 2)
                            - np.sin(phi))
        pct = 50 * self.friction / np.cos(phi) * (Hs ** 2 + Ht ** 2) / (Hs + Ht)
        return float(pct / 100)

    def loss_torque_at_wheel(self, output_torque_at_wheel: float) -> float:
        """Extra wheel torque the mesh costs, given the torque the generator
        reflects to the wheel. Constant-fraction model."""
        f = self.mesh_loss_fraction()
        return output_torque_at_wheel * f / (1 - f)

    def summary(self, power_w: float = 822.0, wheel_rpm: float = 8700.0) -> dict:
        return {
            "teeth": f"{self.z_pinion}/{self.z_gear}",
            "ratio": self.ratio,
            "plates": f"{self.plates_pinion}+{self.plates_gear}",
            "center_mm": self.center_distance_mm,
            "pinion_od_mm": self.outside_dia_mm(self.z_pinion),
            "gear_od_mm": self.outside_dia_mm(self.z_gear),
            "pinion_root_mm": self.root_dia_mm(self.z_pinion),
            "contact_ratio": self.contact_ratio(),
            "pitch_v_m_s": self.pitch_velocity(wheel_rpm),
            "bending_MPa": self.bending_stress(power_w, wheel_rpm) / 1e6,
            "pinion_margin": self.bending_margin(power_w, wheel_rpm),
            "gear_margin": self.bending_margin(power_w, wheel_rpm, pinion=False),
            "contact_MPa": self.contact_stress(power_w, wheel_rpm) / 1e6,
            "mesh_loss": self.mesh_loss_fraction(),
            "bearing_load_N": self.bearing_load(power_w, wheel_rpm),
        }


HUB_MIN_PINION_ROOT_MM = 24.4  # pinion must clear the hub bolt circle


def candidate_pairs():
    """The pairs recommended in docs/gears.md."""
    return {
        "6:1 baseline": GearPair(16, 97, plates_pinion=4, plates_gear=3),
        "6:1 no shift": GearPair(17, 103, plates_pinion=4, plates_gear=3),
        "5:1 fallback": GearPair(17, 86, plates_pinion=4, plates_gear=3),
        "5:3 compact": GearPair(18, 30),
        "5:3 more room": GearPair(30, 50),
    }


def from_toml(section: dict) -> GearPair:
    """Build from a [gears] table in baseline.toml."""
    return GearPair(
        z_pinion=int(section["z_pinion"]),
        z_gear=int(section["z_gear"]),
        module_mm=float(section.get("module_mm", 2.0)),
        pressure_angle_deg=float(section.get("pressure_angle_deg", 20.0)),
        plates_pinion=int(section.get("plates_pinion", 3)),
        plates_gear=int(section.get("plates_gear", 3)),
        friction=float(section.get("friction", 0.17)),
    )


if __name__ == "__main__":
    print("Shaft power 822 W at 8,700 rpm wheel (740 W best 1 s / 0.9)")
    for name, g in candidate_pairs().items():
        s = g.summary()
        print(f"\n{name}")
        for k, v in s.items():
            print(f"  {k:16s} {v:.3f}" if isinstance(v, float) else f"  {k:16s} {v}")
