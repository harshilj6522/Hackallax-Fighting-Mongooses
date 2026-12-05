"""Material and printer database for the Hackallax wheel, with design allowables.

Data lives in `data/materials.toml`. Check each entry's `verified` and `evidence` fields:
no value in the file has been confirmed against its source PDF yet (see the file header).

Units: SI in the dataclass (Pa, kg/m^3, deg C, m). The TOML keeps MPa and mm.

Design allowable
----------------
    sigma_allow = S_dir * f_moisture * f_process / SF

S_dir      TDS tensile strength in the chosen direction ("xy" in-plane, "z" across layers).
           For metals, the yield strength when known.
f_moisture 1.0 for "dry"; `conditioned_strength_factor` for "conditioned" (nylon at
           equilibrium with room air, roughly 50 % RH). These factors are typical
           assumptions, not TDS values.
f_process  Knockdown from TDS coupons to a real part. Assumption: FDM 0.70 (voids, seams,
           layer-start defects, stress raisers at bucket roots; the TDS coupons are ideal,
           annealed and dry), SLS 0.85, machined stock or metal 1.0.
SF         Safety factor on top of that. Default 3.0 for a spinning part near people.
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "materials.toml"

MPA = 1e6

#: Coupon-to-part knockdown by process (assumption, see module docstring).
PROCESS_KNOCKDOWN = {"fdm": 0.70, "sls": 0.85, "metal": 1.0}

DEFAULT_SAFETY_FACTOR = 3.0


@dataclass(frozen=True)
class Material:
    """One material. Strengths and moduli in Pa, density kg/m^3, temperatures deg C."""

    key: str
    name: str
    process: str                      # "fdm", "sls" or "metal" (also isotropic stock plastics)
    density: float                    # kg/m^3
    tensile_xy: float                 # Pa, in-plane (or isotropic) tensile strength
    tensile_z: float                  # Pa, across layers; equals tensile_xy for isotropic
    modulus_xy: float                 # Pa
    modulus_z: float                  # Pa
    poisson: float
    yield_strength: float | None = None   # Pa, metals
    elongation_xy: float | None = None    # %
    elongation_z: float | None = None     # %
    hdt_045: float | None = None          # deg C at 0.45 MPa
    hdt_18: float | None = None           # deg C at 1.8 MPa
    max_service_temp: float | None = None  # deg C, rough
    conditioned_strength_factor: float = 1.0
    conditioned_modulus_factor: float = 1.0
    print_notes: str = ""
    cost_note: str = ""
    source: str = ""
    verified: bool = False
    evidence: str = "typical"
    unverified_fields: tuple[str, ...] = ()
    notes: str = ""

    def strength(self, direction: str = "xy") -> float:
        """TDS tensile strength [Pa] in direction "xy" or "z"."""
        return _pick(self.tensile_xy, self.tensile_z, direction)

    def modulus(self, direction: str = "xy", condition: str = "dry") -> float:
        """Tensile modulus [Pa], with the moisture factor for "conditioned"."""
        E = _pick(self.modulus_xy, self.modulus_z, direction)
        return E * (self.conditioned_modulus_factor if _check_condition(condition) == "conditioned" else 1.0)


@dataclass(frozen=True)
class Printer:
    """Printer build volume [m]."""

    key: str
    name: str
    build_x: float
    build_y: float
    build_z: float
    enclosed: bool
    stock_hardened_nozzle: bool
    source: str = ""
    verified: bool = False
    notes: str = ""


def _pick(xy: float, z: float, direction: str) -> float:
    d = direction.lower()
    if d == "xy":
        return xy
    if d == "z":
        return z
    raise ValueError(f"direction must be 'xy' or 'z', got {direction!r}")


def _check_condition(condition: str) -> str:
    c = condition.lower()
    if c not in ("dry", "conditioned"):
        raise ValueError(f"condition must be 'dry' or 'conditioned', got {condition!r}")
    return c


def _mpa(d: dict, k: str) -> float | None:
    return d[k] * MPA if k in d else None


def _load(path: Path = DATA_FILE) -> tuple[dict[str, Material], dict[str, Printer]]:
    with open(path, "rb") as f:
        data = tomllib.load(f)
    mats: dict[str, Material] = {}
    for key, d in data.get("materials", {}).items():
        txy = d["tensile_xy_mpa"] * MPA
        exy = d["modulus_xy_mpa"] * MPA
        mats[key] = Material(
            key=key,
            name=d["name"],
            process=d["process"],
            density=d["density_kg_m3"],
            tensile_xy=txy,
            tensile_z=_mpa(d, "tensile_z_mpa") or txy,
            modulus_xy=exy,
            modulus_z=_mpa(d, "modulus_z_mpa") or exy,
            poisson=d["poisson"],
            yield_strength=_mpa(d, "yield_mpa"),
            elongation_xy=d.get("elongation_xy_pct"),
            elongation_z=d.get("elongation_z_pct"),
            hdt_045=d.get("hdt_045_c"),
            hdt_18=d.get("hdt_18_c"),
            max_service_temp=d.get("max_service_c"),
            conditioned_strength_factor=d.get("conditioned_strength_factor", 1.0),
            conditioned_modulus_factor=d.get("conditioned_modulus_factor", 1.0),
            print_notes=d.get("print_notes", ""),
            cost_note=d.get("cost_note", ""),
            source=d.get("source", ""),
            verified=bool(d.get("verified", False)),
            evidence=d.get("evidence", "typical"),
            unverified_fields=tuple(d.get("unverified_fields", ())),
            notes=d.get("notes", ""),
        )
    printers: dict[str, Printer] = {}
    for key, d in data.get("printers", {}).items():
        printers[key] = Printer(
            key=key,
            name=d["name"],
            build_x=d["build_x_mm"] / 1e3,
            build_y=d["build_y_mm"] / 1e3,
            build_z=d["build_z_mm"] / 1e3,
            enclosed=bool(d.get("enclosed", False)),
            stock_hardened_nozzle=bool(d.get("stock_hardened_nozzle", False)),
            source=d.get("source", ""),
            verified=bool(d.get("verified", False)),
            notes=d.get("notes", ""),
        )
    return mats, printers


_MATERIALS, _PRINTERS = _load()


def get_material(key: str | Material) -> Material:
    """Look up a material by key (e.g. "bambu_paht_cf"). A Material passes through."""
    if isinstance(key, Material):
        return key
    try:
        return _MATERIALS[key]
    except KeyError:
        raise KeyError(f"unknown material {key!r}; known: {', '.join(sorted(_MATERIALS))}") from None


def list_materials(process: str | None = None) -> list[str]:
    """Material keys, optionally filtered by process ("fdm", "sls", "metal")."""
    return [k for k, m in _MATERIALS.items() if process is None or m.process == process]


def get_printer(key: str | Printer) -> Printer:
    """Look up a printer by key (e.g. "bambu_x1c")."""
    if isinstance(key, Printer):
        return key
    try:
        return _PRINTERS[key]
    except KeyError:
        raise KeyError(f"unknown printer {key!r}; known: {', '.join(sorted(_PRINTERS))}") from None


def list_printers() -> list[str]:
    return list(_PRINTERS)


def knocked_down_strength(material: str | Material, direction: str = "xy",
                          condition: str = "dry") -> float:
    """Expected strength of a real part [Pa]: S_dir * f_moisture * f_process, no safety factor.

    Use this as the "it breaks here" estimate (burst speed, fail threshold).
    For metals the yield strength is used when known.
    """
    m = get_material(material)
    s = m.yield_strength if (m.process == "metal" and m.yield_strength) else m.strength(direction)
    f_moist = m.conditioned_strength_factor if _check_condition(condition) == "conditioned" else 1.0
    return s * f_moist * PROCESS_KNOCKDOWN[m.process]


def design_allowable(material: str | Material, direction: str = "xy", condition: str = "dry",
                     safety_factor: float = DEFAULT_SAFETY_FACTOR) -> float:
    """Design allowable stress [Pa] = knocked_down_strength / safety_factor.

    direction: "xy" (in the print plane; hoop and radial stress in a wheel printed flat) or
    "z" (across layers). condition: "dry" (freshly dried / annealed) or "conditioned"
    (nylon after days in room air). See the module docstring for the knockdown factors.
    """
    if safety_factor <= 0:
        raise ValueError("safety_factor must be positive")
    return knocked_down_strength(material, direction, condition) / safety_factor


def max_rim_speed(material: str | Material, direction: str = "xy", condition: str = "dry",
                  safety_factor: float = DEFAULT_SAFETY_FACTOR) -> float:
    """Allowable thin-rim speed U = sqrt(sigma_allow / rho) [m/s] (bare rim, no bucket load)."""
    m = get_material(material)
    return (design_allowable(m, direction, condition, safety_factor) / m.density) ** 0.5


if __name__ == "__main__":
    print(f"{'key':18s} {'proc':5s} {'rho':>6s} {'S_xy':>6s} {'S_z':>6s} {'E_xy':>7s} "
          f"{'allow dry':>9s} {'allow cond':>10s} {'U_max':>6s}  evidence")
    for k in list_materials():
        m = get_material(k)
        print(f"{k:18s} {m.process:5s} {m.density:6.0f} {m.tensile_xy / MPA:6.0f} {m.tensile_z / MPA:6.0f} "
              f"{m.modulus_xy / MPA:7.0f} {design_allowable(m) / MPA:9.1f} "
              f"{design_allowable(m, condition='conditioned') / MPA:10.1f} "
              f"{max_rim_speed(m, condition='conditioned'):6.0f}  {m.evidence}{' (verified)' if m.verified else ''}")
    print(f"\nAllowables at SF {DEFAULT_SAFETY_FACTOR}, process knockdowns {PROCESS_KNOCKDOWN}; "
          "U_max is the bare-rim speed, conditioned, in m/s.")
    print("\nPrinters:")
    for k in list_printers():
        p = get_printer(k)
        print(f"  {k:15s} {p.build_x * 1e3:.0f} x {p.build_y * 1e3:.0f} x {p.build_z * 1e3:.0f} mm, "
              f"enclosed={p.enclosed}")
