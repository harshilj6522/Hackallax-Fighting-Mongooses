"""Nozzle layout: internal profile, outer shape, position relative to the wheel.

`nozzle.py` handles the gas dynamics of the jet. This module turns that into a part and a
position:

* Internal profile: 1/4 NPT female inlet port (the quick-connect plug threads in, its bore
  opens to about 8 mm), a converging cone to the throat, a short throat land, and a conical
  diverging section sized for the mean nozzle inlet pressure over the run.
* Position: the jet runs along the tangent to the pitch circle. The bucket tips sweep a
  circle of radius R_tip that crosses the jet line a distance sqrt(R_tip^2 - R^2) before
  the tangent point. The standoff is measured along the jet from the nozzle exit to that
  first-contact point. Everything at the nozzle end must stay outside the tip circle, so the
  tip has to be slender and taper out to the fitting only where the tip circle curves away.
* Standoff trade: a shorter standoff means less jet spreading and entrainment, but less room
  under the jet line for the nozzle tip wall. `min_standoff` gives the geometric limit and
  `standoff_sweep` the loss side.

Coordinates (wheel plane, same as hackallax.cadgen.pelton_bucket):
    X radial (wheel axis at X = 0), Y along the jet, Z axial. The jet line is X = R (pitch
    radius), travelling +Y; the bucket is square to the jet at Y = 0.
Lengths in metres unless a name ends in _mm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import gas, losses, nozzle, supply
from .config import DesignConfig, load_config

# 1/4 NPT female port (ASME B1.20.1): OD at the gauge plane ~13.6 mm, hand-tight engagement
# ~4.1 mm, effective thread length ~10.2 mm, tap drill 7/16 in (11.1 mm).
NPT_QUARTER = dict(major_d=13.7e-3, tap_drill=11.11e-3, thread_len=10.2e-3, tpi=18)


@dataclass
class NozzleLayout:
    # wheel
    pitch_r: float
    tip_r: float
    # internal profile
    inlet_bore: float = 8.0e-3          # bore of the quick-connect plug's NPT end
    converge_half_angle_deg: float = 20.0
    throat_d: float = 4.0e-3
    throat_land: float = 1.0e-3
    exit_d: float = 5.0e-3
    diverge_half_angle_deg: float = 8.0
    # outer shape
    tip_wall: float = 1.0e-3            # wall at the exit lip
    taper_half_angle_deg: float = 15.0  # outer cone from the tip back to the body
    body_d: float = 22.0e-3             # round body around the NPT port
    port: dict = field(default_factory=lambda: dict(NPT_QUARTER))
    port_depth: float = 14.0e-3         # threaded port depth incl. a little clearance
    # position
    standoff: float = 12.0e-3           # exit to first bucket-tip contact, along the jet
    gap: float = 1.5e-3                 # minimum clearance to the bucket tip circle

    # ---- internal lengths ----------------------------------------------------------
    @property
    def converge_len(self) -> float:
        return 0.5 * (self.inlet_bore - self.throat_d) / math.tan(math.radians(self.converge_half_angle_deg))

    @property
    def diverge_len(self) -> float:
        return 0.5 * (self.exit_d - self.throat_d) / math.tan(math.radians(self.diverge_half_angle_deg))

    @property
    def tip_od(self) -> float:
        return self.exit_d + 2 * self.tip_wall

    @property
    def taper_len(self) -> float:
        return 0.5 * (self.body_d - self.tip_od) / math.tan(math.radians(self.taper_half_angle_deg))

    @property
    def flow_len(self) -> float:
        """Flow passages from the exit plane: diverging, land, converging and at least 2 mm of
        8 mm bore. The bore runs on to `port_start` when the outer taper is longer."""
        return self.diverge_len + self.throat_land + self.converge_len + 2.0e-3  # 2 mm of 8 mm bore

    @property
    def overall_len(self) -> float:
        return max(self.flow_len + self.port_depth, self.taper_len + self.port_depth)

    @property
    def port_start(self) -> float:
        """Bottom of the NPT port (tap-drill bore), measured upstream from the exit plane.

        The port sits in the full-diameter body, so when the outer taper is longer than the
        flow passages the 8 mm inlet bore runs on up to it.
        """
        return self.overall_len - self.port_depth

    def profile(self) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
        """Inner (flow + port) and outer radius polylines as (u, r) [m], u upstream from the exit.

        The inner line ends at the port mouth, the outer line runs from the port mouth back
        to the exit lip, so inner + outer is the closed half-section.
        """
        t = math.tan
        u1 = self.diverge_len
        u2 = u1 + self.throat_land
        u3 = u2 + self.converge_len
        r_tap = self.port["tap_drill"] / 2
        drill_point = (r_tap - self.inlet_bore / 2) / t(math.radians(59.0))   # 118 deg tap drill
        inner = [(0.0, self.exit_d / 2), (u1, self.throat_d / 2), (u2, self.throat_d / 2),
                 (u3, self.inlet_bore / 2), (self.port_start - drill_point, self.inlet_bore / 2),
                 (self.port_start, r_tap), (self.overall_len, r_tap)]
        outer = [(self.overall_len, self.body_d / 2), (self.taper_len, self.body_d / 2),
                 (0.0, self.tip_od / 2)]
        return inner, outer

    # ---- position ------------------------------------------------------------------
    @property
    def contact_y(self) -> float:
        """Y where the jet line first meets the bucket tip circle (negative)."""
        return -math.sqrt(self.tip_r ** 2 - self.pitch_r ** 2)

    @property
    def exit_y(self) -> float:
        return self.contact_y - self.standoff

    @property
    def jet_path_to_square(self) -> float:
        """Free-jet length from the exit to where the bucket is square to the jet (Y = 0)."""
        return -self.exit_y

    def outer_radius(self, s):
        """Outer radius of the nozzle at distance s upstream of the exit plane."""
        s = np.asarray(s, float)
        r = 0.5 * self.tip_od + s * math.tan(math.radians(self.taper_half_angle_deg))
        out = np.minimum(r, 0.5 * self.body_d)
        return out

    def room(self, s):
        """Radial room below the jet line before the bucket tip circle, at s upstream of the exit."""
        y = self.exit_y - np.asarray(s, float)
        inside = np.abs(y) < self.tip_r
        x_tip = np.sqrt(np.clip(self.tip_r ** 2 - y ** 2, 0.0, None))
        return np.where(inside, self.pitch_r - x_tip, self.pitch_r)

    def clearance(self, n: int = 400):
        """(s, margin) along the nozzle: room minus outer radius. Must stay above `gap`."""
        s = np.linspace(0.0, self.overall_len, n)
        return s, self.room(s) - self.outer_radius(s)

    @property
    def min_clearance(self) -> float:
        return float(self.clearance()[1].min())


def min_standoff(layout: NozzleLayout) -> float:
    """Smallest standoff where the whole nozzle outline clears the tip circle by `gap` [m]."""
    lo, hi = 0.0, 0.08
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        test = _replace(layout, standoff=mid)
        if test.min_clearance >= layout.gap:
            hi = mid
        else:
            lo = mid
    return hi


def _replace(layout: NozzleLayout, **kw) -> NozzleLayout:
    import dataclasses
    return dataclasses.replace(layout, **kw)


def mean_inlet_pressure(cfg: DesignConfig) -> tuple[float, float, float]:
    """Time-averaged nozzle inlet pressure and temperature over the run, and the start pressure."""
    p, T, p0, _ = inlet_pressures(cfg)
    return p, T, p0


def inlet_pressures(cfg: DesignConfig) -> tuple[float, float, float, float]:
    """(mean p, mean T, start p, end p) at the nozzle inlet over the run [Pa abs, K]."""
    bd = supply.blowdown(cfg, t_end=cfg.run.duration, nozzle_cd=cfg.nozzle.cd)
    p = float(np.trapezoid(bd.p_nozzle_in, bd.t) / cfg.run.duration)
    T = float(np.trapezoid(bd.T_nozzle_in, bd.t) / cfg.run.duration)
    return p, T, float(bd.p_nozzle_in[0]), float(bd.p_nozzle_in[-1])


def design_nozzle(cfg: DesignConfig | None = None, *, tip_r: float | None = None,
                  standoff: float | None = None, **kw) -> tuple[NozzleLayout, nozzle.DivergingDesign]:
    """Size the nozzle from the config: exit for the run-mean inlet pressure, wheel geometry
    from the recommended bucket (tip radius = pitch radius + half the bucket length)."""
    cfg = cfg or load_config()
    p_mean, T_mean, p_start, p_end = inlet_pressures(cfg)
    dd = nozzle.design_diverging_section(p_mean, T_mean, cfg.nozzle.throat_d, p_amb=cfg.run.p_ambient,
                                         half_angle_deg=kw.get("diverge_half_angle_deg", 8.0),
                                         p0_offdesign=np.array([p_start, p_mean, p_end]),
                                         cd=cfg.nozzle.cd)
    pitch_r = cfg.wheel.pitch_d / 2
    if tip_r is None:
        L = 2.5 * cfg.nozzle.design_jet_d          # bucket radial length rule used by the CAD model
        tip_r = pitch_r + L / 2
    lay = NozzleLayout(pitch_r=pitch_r, tip_r=tip_r, throat_d=cfg.nozzle.throat_d,
                       exit_d=float(dd.exit_d), standoff=standoff or cfg.nozzle.standoff, **kw)
    return lay, dd


def standoff_sweep(cfg: DesignConfig | None = None, standoffs=(6e-3, 9e-3, 12e-3, 15e-3, 20e-3, 30e-3),
                   simulate_runs: bool = True) -> list[dict]:
    """Loss and clearance side of the standoff choice.

    For each standoff: jet outer diameter at first contact and where the bucket is square,
    entrainment (fraction of jet kinetic energy lost in the free jet) at the start of the run,
    nozzle clearance to the tip circle, and optionally the full-run average and best 1 s
    from the simulator (which includes the jet-approach losses).
    """
    import dataclasses
    from .simulate import simulate

    cfg = cfg or load_config()
    lay, _ = design_nozzle(cfg)
    st = supply.supply_state(cfg.tank.p0, cfg.tank.T0, cfg, nozzle_cd=cfg.nozzle.cd)
    js = nozzle.jet_state(st.p_nozzle_in, st.T_nozzle_in, throat_d=cfg.nozzle.throat_d,
                          ke_efficiency=cfg.nozzle.ke_efficiency, cd=cfg.nozzle.cd)
    d_jet = float(js.d_expanded)
    c = float(js.c)
    rows = []
    for s in standoffs:
        l2 = _replace(lay, standoff=s)
        x_sq = l2.jet_path_to_square
        ent = losses.jet_entrainment(x_sq / d_jet, c, cfg.tank.T0)
        row = dict(standoff_mm=s * 1e3,
                   jet_d_contact_mm=nozzle.jet_spread(s, d_jet) * 1e3,
                   jet_d_square_mm=nozzle.jet_spread(x_sq, d_jet) * 1e3,
                   path_to_square_mm=x_sq * 1e3,
                   x_over_d=x_sq / d_jet,
                   ke_loss_pct=100 * (1 - ent["mean_velocity_ratio"]),
                   in_core=x_sq / d_jet <= ent["core_length_d"],
                   clearance_mm=(l2.min_clearance) * 1e3,
                   fits=l2.min_clearance >= lay.gap)
        if simulate_runs:
            c2 = dataclasses.replace(cfg, nozzle=dataclasses.replace(cfg.nozzle, standoff=s))
            r = simulate(c2, dt=5e-3)
            row.update(avg_W=r.average_power, peak_W=r.peak_1s[0])
        rows.append(row)
    return rows


def body_stress(p_gauge: float, bore_d: float, outer_d: float) -> dict:
    """Lame thick-wall hoop and radial stress at the bore of a closed cylinder [Pa]."""
    a, b = bore_d / 2, outer_d / 2
    hoop = p_gauge * (b * b + a * a) / (b * b - a * a)
    axial = p_gauge * a * a / (b * b - a * a)
    return dict(hoop=hoop, radial=-p_gauge, axial=axial, von_mises=math.sqrt(
        0.5 * ((hoop + p_gauge) ** 2 + (hoop - axial) ** 2 + (axial + p_gauge) ** 2)))


def bracket_loads(cfg: DesignConfig | None = None) -> dict:
    """Jet reaction at the start of the run (largest) [N]."""
    cfg = cfg or load_config()
    st = supply.supply_state(cfg.tank.p0, cfg.tank.T0, cfg, nozzle_cd=cfg.nozzle.cd)
    lay, dd = design_nozzle(cfg)
    js = nozzle.jet_state(st.p_nozzle_in, st.T_nozzle_in, throat_d=cfg.nozzle.throat_d,
                          ke_efficiency=cfg.nozzle.ke_efficiency, exit_d=lay.exit_d, cd=cfg.nozzle.cd)
    return dict(thrust=float(js.thrust), mdot=float(js.mdot), c=float(js.c), p_in_psig=gas.pa_to_psig(st.p_nozzle_in))


def build_step(layout: NozzleLayout, path="cad/nozzle/nozzle.step"):
    """Revolved nozzle body in mm (threads not modelled: the port is the 7/16 in tap-drill bore).

    The jet axis is X: exit plane at X = 0, port mouth at X = overall length, so the jet
    leaves towards -X.
    """
    import cadquery as cq
    from pathlib import Path

    inner, outer = layout.profile()
    pts = [(u * 1e3, r * 1e3) for u, r in inner + outer]
    prof = cq.Workplane("XY").polyline(pts).close()
    solid = prof.revolve(360, (0, 0, 0), (1, 0, 0)).val()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    cq.exporters.export(cq.Workplane().add(solid), str(path))
    return path, solid


def report(cfg: DesignConfig | None = None, simulate_runs: bool = True) -> str:
    cfg = cfg or load_config()
    lay, dd = design_nozzle(cfg)
    p_mean, T_mean, p_start = mean_inlet_pressure(cfg)
    ms = min_standoff(lay)
    loads = bracket_loads(cfg)
    lines = [
        "Nozzle",
        f"  throat {lay.throat_d * 1e3:.2f} mm, exit {lay.exit_d * 1e3:.2f} mm (area ratio {dd.area_ratio:.2f}, "
        f"design inlet {gas.pa_to_psig(p_mean):.0f} psig = run mean)",
        f"  converge {lay.converge_half_angle_deg:.0f} deg half angle, {lay.converge_len * 1e3:.1f} mm; "
        f"land {lay.throat_land * 1e3:.1f} mm; diverge {lay.diverge_half_angle_deg:.0f} deg, {lay.diverge_len * 1e3:.1f} mm",
        f"  off-design p_exit/p_amb at start / mean / end of run: "
        + ", ".join(f"{v:.2f}" for v in np.atleast_1d(dd.p_exit_over_amb))
        + f"; separation flagged: {bool(np.any(dd.separation_likely))}",
        f"  tip OD {lay.tip_od * 1e3:.1f} mm, outer taper {lay.taper_half_angle_deg:.0f} deg to a {lay.body_d * 1e3:.0f} mm body, "
        f"overall {lay.overall_len * 1e3:.1f} mm",
        f"  jet reaction at start {loads['thrust']:.1f} N (mdot {loads['mdot'] * 1e3:.1f} g/s, c {loads['c']:.0f} m/s)",
        "",
        "Position",
        f"  pitch radius {lay.pitch_r * 1e3:.1f} mm, bucket tip radius {lay.tip_r * 1e3:.2f} mm",
        f"  jet meets the tip circle {-lay.contact_y * 1e3:.1f} mm before the tangent point",
        f"  standoff {lay.standoff * 1e3:.1f} mm -> free jet to square bucket {lay.jet_path_to_square * 1e3:.1f} mm",
        f"  minimum standoff for {lay.gap * 1e3:.1f} mm clearance: {ms * 1e3:.1f} mm; "
        f"clearance at the chosen standoff {lay.min_clearance * 1e3:.2f} mm",
        "",
        "Body pressure (gauge). Design case: full tank pressure, in case the regulator fails open",
    ]
    for label, pg in (("running (start of run)", p_start - gas.P_ATM),
                      ("full tank", cfg.tank.p0 - gas.P_ATM)):
        port = body_stress(pg, lay.port["major_d"], lay.body_d)
        tip = body_stress(pg, lay.throat_d, lay.tip_od + 2 * lay.diverge_len
                          * math.tan(math.radians(lay.taper_half_angle_deg)))
        lines.append(f"  {label}, {gas.pa_to_psig(pg + gas.P_ATM):.0f} psig: hoop at the NPT thread root "
                     f"({lay.port['major_d'] * 1e3:.1f} mm in {lay.body_d * 1e3:.0f} mm) {port['hoop'] / 1e6:.1f} MPa, "
                     f"at the throat {tip['hoop'] / 1e6:.1f} MPa")
    if simulate_runs:
        lines += ["", "Standoff sweep (start of run; avg and best 1 s from full simulated runs)",
                  "  standoff  jet@contact  jet@square  x/d  KE lost  clearance  fits   avg W  best 1 s W"]
        for r in standoff_sweep(cfg):
            lines.append(f"  {r['standoff_mm']:6.1f}   {r['jet_d_contact_mm']:9.1f}   {r['jet_d_square_mm']:9.1f} "
                         f"{r['x_over_d']:5.1f} {r['ke_loss_pct']:6.1f}%  {r['clearance_mm']:8.2f}  "
                         f"{'yes' if r['fits'] else 'NO ':>4}  {r['avg_W']:6.0f}  {r['peak_W']:8.0f}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
