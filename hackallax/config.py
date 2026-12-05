"""Design configuration: loads `data/baseline.toml` into nested dataclasses.

Every number from the design notes lives in the TOML so a re-run after measuring the
hose is one edit. Use `load_config()` for the baseline or `load_config(path)` for a copy.
Values in the TOML are in the units named in their keys and converted to SI here.
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import gas

DATA_DIR = Path(__file__).parent / "data"


@dataclass
class TankConfig:
    volume: float          # m^3
    p0: float              # Pa abs at start of run
    T0: float              # K
    polytropic_n: float    # 1.0 isothermal .. 1.4 adiabatic


@dataclass
class SupplyConfig:
    restriction_d: float   # m, equivalent orifice diameter of hose + quick-disconnects
    restriction_cd: float
    regulator_p: float | None = None   # Pa abs regulator set pressure; None = no regulator
    regulator_dropout: float = 0.0     # Pa, tank must exceed set pressure by this to regulate
    regulator_unlimited: bool = False  # True: regulator outlet and temperature held for the whole run


@dataclass
class NozzleConfig:
    throat_d: float        # m
    ke_efficiency: float   # fraction of ideal jet kinetic energy actually delivered
    design_jet_d: float    # m, jet diameter used for bucket sizing
    standoff: float        # m, nozzle tip to bucket distance
    count: int = 1
    cd: float = 0.95       # throat discharge coefficient
    exit_d: float | None = None  # m, diverging-section exit; None = converging only


@dataclass
class WheelConfig:
    type: str              # "pelton" or "turgo"
    pitch_d: float         # m
    k: float               # relative-velocity retention across the bucket
    exit_angle_deg: float  # beta, deflection measured from full reversal (Pelton)
    turgo_jet_angle_deg: float
    belt_ratio: float      # drive ratio, wheel rpm / generator rpm (set from the gear teeth when drive = gears)
    bucket_count: int | None = None          # Pelton; None = Tygun rule
    bucket_width: float | None = None        # m, Pelton bucket axial width; None = 4.5 jet d
    turgo_blade_count: int = 22
    turgo_blade_inlet_deg: float | None = 24.3  # None = blade always matched (unphysical runaway)


@dataclass
class HousingConfig:
    shroud: bool = False           # stationary close shroud around the bucket path
    axial_gap: float | None = 10e-3  # m, disc-to-housing gap each side; None = no housing


@dataclass
class DriveConfig:
    """'belt' (timing belt loss model) or 'gears' (spur pair; ratio from the tooth counts)."""
    type: str = "belt"


@dataclass
class GearsConfig:
    z_pinion: int = 16             # on the wheel hub
    z_gear: int = 80               # on the generator
    module_mm: float = 2.0
    pressure_angle_deg: float = 20.0
    plates_pinion: int = 3
    plates_gear: int = 3
    friction: float = 0.17         # guess, greased aluminum on aluminum

    @property
    def ratio(self) -> float:
        return self.z_gear / self.z_pinion


@dataclass
class RunConfig:
    duration: float        # s
    p_ambient: float       # Pa


@dataclass
class GeneratorConfig:
    """Minimal load model so the mechanical side can be simulated.

    The electronics team owns the real generator / load design; this is just
    E = Ke*rpm, I = E/(R_w+R_L), T = Kt*I + T_nl.
    """
    name: str
    ke_v_per_rpm: float
    kt: float
    r_winding: float
    t_noload: float
    r_load: float


@dataclass
class DesignConfig:
    tank: TankConfig
    supply: SupplyConfig
    nozzle: NozzleConfig
    wheel: WheelConfig
    run: RunConfig
    generator: GeneratorConfig
    material: str
    printer: str
    extra: dict = field(default_factory=dict)
    housing: HousingConfig = field(default_factory=HousingConfig)
    drive: DriveConfig = field(default_factory=DriveConfig)
    gears: GearsConfig = field(default_factory=GearsConfig)


def load_config(path: str | Path | None = None) -> DesignConfig:
    path = Path(path) if path else DATA_DIR / "baseline.toml"
    with open(path, "rb") as f:
        d = tomllib.load(f)
    t, s, n, w, r, g = d["tank"], d["supply"], d["nozzle"], d["wheel"], d["run"], d["generator"]
    drive = DriveConfig(type=d.get("drive", {}).get("type", "belt"))
    gk = {k: v for k, v in d.get("gears", {}).items() if k in GearsConfig.__dataclass_fields__}
    gears_cfg = GearsConfig(**gk)
    ratio = gears_cfg.ratio if drive.type == "gears" else w["belt_ratio"]
    return DesignConfig(
        tank=TankConfig(
            volume=t["volume_gal"] * gas.GALLON,
            p0=gas.psig_to_pa(t["p0_psig"]),
            T0=t["T0_K"],
            polytropic_n=t["polytropic_n"],
        ),
        supply=SupplyConfig(
            restriction_d=s["restriction_d_mm"] / 1e3,
            restriction_cd=s["restriction_cd"],
            regulator_p=gas.psig_to_pa(s["regulator_psig"]) if s.get("regulator_psig") is not None else None,
            regulator_dropout=s.get("regulator_dropout_psi", 0.0) * gas.PSI,
            regulator_unlimited=bool(s.get("regulator_unlimited", False)),
        ),
        nozzle=NozzleConfig(
            throat_d=n["throat_d_mm"] / 1e3,
            ke_efficiency=n["ke_efficiency"],
            design_jet_d=n["design_jet_d_mm"] / 1e3,
            standoff=n["standoff_mm"] / 1e3,
            count=n.get("count", 1),
            cd=n.get("cd", 0.95),
            exit_d=n["exit_d_mm"] / 1e3 if n.get("exit_d_mm") else None,
        ),
        wheel=WheelConfig(
            type=w["type"],
            pitch_d=w["pitch_d_mm"] / 1e3,
            k=w["k"],
            exit_angle_deg=w["exit_angle_deg"],
            turgo_jet_angle_deg=w["turgo_jet_angle_deg"],
            belt_ratio=ratio,
            bucket_count=w.get("bucket_count"),
            bucket_width=w["bucket_width_mm"] / 1e3 if w.get("bucket_width_mm") else None,
            turgo_blade_count=w.get("turgo_blade_count", 22),
            turgo_blade_inlet_deg=w.get("turgo_blade_inlet_deg", 24.3),
        ),
        run=RunConfig(duration=r["duration_s"], p_ambient=r.get("p_ambient_pa", gas.P_ATM)),
        generator=GeneratorConfig(**g),
        material=d["build"]["material"],
        printer=d["build"]["printer"],
        extra=d.get("extra", {}),
        housing=HousingConfig(
            shroud=bool(d.get("housing", {}).get("shroud", False)),
            axial_gap=(d["housing"]["axial_gap_mm"] / 1e3 if d.get("housing", {}).get("axial_gap_mm") is not None
                       else (10e-3 if d.get("housing", {}).get("enclosed", True) else None)),
        ),
        drive=drive,
        gears=gears_cfg,
    )


def notes_config(path: str | Path | None = None) -> DesignConfig:
    """The original design notes' assumptions, for checking the models against the notes.

    4 mm / Cd 0.8 supply restriction, no regulator, 3.5 mm throat, 6 mm design jet, Tygun
    bucket count, 4:1 belt, no shroud, 20 ohm load.
    """
    import dataclasses
    cfg = load_config(path)
    return dataclasses.replace(
        cfg,
        supply=dataclasses.replace(cfg.supply, restriction_d=4.0e-3, restriction_cd=0.8, regulator_p=None),
        nozzle=dataclasses.replace(cfg.nozzle, throat_d=3.5e-3, design_jet_d=6.0e-3),
        wheel=dataclasses.replace(cfg.wheel, bucket_count=None, bucket_width=None, belt_ratio=4.0),
        housing=HousingConfig(),
        drive=DriveConfig(),
        generator=dataclasses.replace(cfg.generator, r_load=20.0),
    )
