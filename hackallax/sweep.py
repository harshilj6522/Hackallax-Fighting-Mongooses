"""Parameter sweeps over full simulated runs.

Each point is a complete `simulate.simulate` run, scored on 30 s average and best 1 s load
power. A sweep takes a list of named variants; each variant is a function that returns a
modified config plus extra keyword arguments for `simulate`.

    python -m hackallax.sweep            # runs the standard sweeps below
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Callable, Iterable

from . import gas, materials, structures
from .config import DesignConfig, load_config
from .simulate import simulate

Variant = Callable[[DesignConfig], tuple[DesignConfig, dict]]


@dataclass
class SweepRow:
    label: str
    average: float
    peak_1s: float
    peak_rpm: float
    peak_rim_speed: float
    peak_voltage: float
    peak_current: float
    rim_ok: bool          # peak rim speed under the material's allowable (bare rim)


def _replace(cfg: DesignConfig, section: str, **kw) -> DesignConfig:
    return dataclasses.replace(cfg, **{section: dataclasses.replace(getattr(cfg, section), **kw)})


def run_variants(variants: Iterable[tuple[str, Variant]], cfg: DesignConfig | None = None,
                 dt: float = 4e-3, safety_factor: float = 3.0) -> list[SweepRow]:
    cfg = cfg or load_config()
    rows = []
    for label, fn in variants:
        c2, kw = fn(cfg)
        res = simulate(c2, dt=dt, **kw)
        pk, _ = res.peak_1s
        U = res.omega.max() * c2.wheel.pitch_d / 2
        U_allow = materials.max_rim_speed(c2.material, condition="conditioned", safety_factor=safety_factor)
        rows.append(SweepRow(label, res.average_power, pk, res.wheel_rpm.max(), U,
                             float(max(res.load_voltage.max(), 0)) if res.load_voltage.size else 0.0,
                             float(max(res.current.max(), 0)) if res.current.size else 0.0,
                             U <= U_allow))
    return rows


def format_rows(title: str, rows: list[SweepRow]) -> str:
    out = [title, f"{'variant':34s} {'avg W':>7s} {'1s W':>7s} {'rpm':>7s} {'U m/s':>6s} "
                  f"{'V':>5s} {'A':>5s}  rim"]
    for r in rows:
        out.append(f"{r.label:34s} {r.average:7.0f} {r.peak_1s:7.0f} {r.peak_rpm:7.0f} "
                   f"{r.peak_rim_speed:6.0f} {r.peak_voltage:5.0f} {r.peak_current:5.1f}  "
                   f"{'ok' if r.rim_ok else 'OVER'}")
    return "\n".join(out)


# ---- ready-made variant builders ------------------------------------------------------

def load_variants(r_loads: Iterable[float]) -> list[tuple[str, Variant]]:
    """Placeholder generator load resistance. The electronics team owns the real choice."""
    return [(f"R_L {r:g} ohm", lambda c, r=r: (_replace(c, "generator", r_load=r), {}))
            for r in r_loads]


def belt_variants(ratios: Iterable[float]) -> list[tuple[str, Variant]]:
    return [(f"belt {r:g}:1", lambda c, r=r: (_replace(c, "wheel", belt_ratio=r), {}))
            for r in ratios]


def throat_variants(diameters_mm: Iterable[float], jet_per_throat: float = 6.0 / 3.5
                    ) -> list[tuple[str, Variant]]:
    """Throat diameter; design jet diameter (and so bucket size) scales with the throat."""
    return [(f"throat {d:g} mm (jet {d * jet_per_throat:.1f})",
             lambda c, d=d: (_replace(c, "nozzle", throat_d=d / 1e3,
                                      design_jet_d=d * jet_per_throat / 1e3), {}))
            for d in diameters_mm]


def pitch_variants(diameters_mm: Iterable[float]) -> list[tuple[str, Variant]]:
    return [(f"pitch D {d:g} mm", lambda c, d=d: (_replace(c, "wheel", pitch_d=d / 1e3), {}))
            for d in diameters_mm]


def windage_variants() -> list[tuple[str, Variant]]:
    """Bucket windage drag coefficient (the least certain loss) and a stationary shroud."""
    out = []
    for cd in ("low", "nominal", "high"):
        out.append((f"bucket windage {cd}", lambda c, cd=cd: (c, {"loss_overrides": {"bucket_cd": cd}})))
    out.append(("nominal + shroud", lambda c: (c, {"loss_overrides": {"geom_shroud": True}})))
    out.append(("no losses (notes' model)", lambda c: (c, {"include_losses": False})))
    return out


def supply_variants(cases: Iterable[tuple[float, float]]) -> list[tuple[str, Variant]]:
    """(restriction diameter mm, Cd) for the hose + quick-connect."""
    return [(f"supply {d:g} mm Cd {cd:g}",
             lambda c, d=d, cd=cd: (_replace(c, "supply", restriction_d=d / 1e3, restriction_cd=cd), {}))
            for d, cd in cases]


def standard_sweeps(cfg: DesignConfig | None = None, dt: float = 4e-3) -> str:
    cfg = cfg or load_config()
    blocks = [
        ("Bucket windage uncertainty and shroud", windage_variants()),
        ("Supply restriction (hose + quick-connect)", supply_variants([(4.0, 0.8), (5.0, 0.6), (5.0, 0.7), (5.0, 0.8)])),
        ("Nozzle throat", throat_variants([3.0, 3.5, 4.0, 4.5])),
        ("Belt ratio (wheel : generator)", belt_variants([3.0, 4.0, 5.0, 6.0])),
        ("Placeholder load resistance", load_variants([10, 16.5, 20, 30, 40])),
        ("Wheel pitch diameter", pitch_variants([160, 180, 200, 220])),
    ]
    return "\n\n".join(format_rows(title, run_variants(v, cfg, dt=dt)) for title, v in blocks)


if __name__ == "__main__":
    print(standard_sweeps())
