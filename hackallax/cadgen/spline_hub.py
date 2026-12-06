"""Generator-side gear hub: the organizers' female spline socket, a bolted flange for the
97-tooth aluminum gear, and two 608 pockets so the hub can also ride on a stationary 8 mm rod.

Torque goes motor spline -> printed socket -> flange bolts -> gear plates. The 8 mm rod only
locates the hub radially and never carries torque, so no set screw or flat on the rod is needed.

Coordinates follow cad/dyno/Spline_Geometry.step: axis along +x, the socket opens at x = 3
toward the motor. All sizes in mm.

    python -m hackallax.cadgen.spline_hub      # writes cad/archive/spline-hub/ (superseded: final CAD keys the gear on gear connectors)
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPLINE_STEP = ROOT / "cad" / "dyno" / "Spline_Geometry.step"


@dataclass
class HubParams:
    x_open: float = 3.0          # socket mouth, from the organizers' file
    x_socket_end: float = 37.0   # end of their socket body (32 mm deep + 2 mm floor)
    body_od: float = 46.0        # 7 mm wall over the 32.5 mm socket major diameter
    gear_bore: float = 46.0      # gear plates' centre hole, cut to fit the pilot
    gear_plates: int = 3
    plate: float = 3.175
    flange_od: float = 72.0
    flange_t: float = 6.0
    bolt_circle: float = 58.0
    bolt_n: int = 6
    bolt_hole: float = 4.4       # M4 clearance
    bearing_od: float = 22.0     # 608
    bearing_w: float = 7.0
    # 0 by default: a bearing end makes the hub 18 mm longer, and the hub already sits inside
    # the bucket tip circle, so every mm pushes the wheel further out (see cad/frame.py)
    bearing_count: int = 0
    web: float = 0.0             # between socket floor and bearings (use 4 with bearings)
    rod_clear: float = 9.0       # rod tip passes the web without touching

    @property
    def x_flange0(self) -> float:
        return self.x_open + self.gear_plates * self.plate

    @property
    def x_end(self) -> float:
        return self.x_socket_end + self.web + self.bearing_count * self.bearing_w


def socket_void():
    """The empty space inside the organizers' socket, so their clearances carry over."""
    import cadquery as cq
    solids = cq.importers.importStep(str(SPLINE_STEP)).solids().vals()
    sock = min(solids, key=lambda s: s.Volume())  # the thin socket shell, not the male hub
    bb = sock.BoundingBox()
    r = max(bb.ymax, bb.zmax)
    env = cq.Workplane("YZ").workplane(offset=bb.xmin).circle(r).extrude(bb.xmax - bb.xmin)
    return env.cut(cq.Workplane().add(sock)).val(), bb


def build_hub(p: HubParams | None = None):
    import cadquery as cq
    p = p or HubParams()
    void, bb = socket_void()
    yz = lambda x: cq.Workplane("YZ").workplane(offset=x)
    body = yz(p.x_open).circle(p.body_od / 2).extrude(p.x_end - p.x_open)
    flange = yz(p.x_flange0).circle(p.flange_od / 2).extrude(p.flange_t)
    hub = body.union(flange).cut(cq.Workplane().add(void))
    holes = (yz(p.x_open - 1).polarArray(p.bolt_circle / 2, 0, 360, p.bolt_n)
             .circle(p.bolt_hole / 2).extrude(p.x_flange0 + p.flange_t - p.x_open + 2))
    hub = hub.cut(holes)
    if p.bearing_count == 0:
        return hub
    xb = p.x_socket_end + p.web
    hub = hub.cut(yz(xb).circle(p.bearing_od / 2).extrude(p.x_end - xb + 1))
    hub = hub.cut(yz(p.x_socket_end - 1).circle(p.rod_clear / 2).extrude(p.web + 2))
    return hub


def torque_check(t_gen: float = 6.4, p: HubParams | None = None, bearing_teeth: int = 2) -> dict:
    """Stresses at the generator torque t_gen (N m). 6.4 N m = Kt 0.682 x 8.6 A + 0.48 no-load,
    the Baldor at the best 1 s. bearing_teeth: how many of the 6 teeth take load given the
    0.25 mm clearance and print error (a guess)."""
    p = p or HubParams()
    r_mean = (16.25 + 14.25) / 2 / 1000
    f_tooth = t_gen / r_mean / bearing_teeth
    flank = 1.75 * 30.0  # mm^2: engaged flank height x engaged length (30 of 32 mm)
    f_bolt = t_gen / (p.bolt_circle / 2000) / (p.bolt_n / 2)  # half the bolts share it
    return {
        "spline flank pressure MPa": f_tooth / flank,
        "bolt force N": f_bolt,
        "bolt bearing on plastic flange MPa": f_bolt / (4 * p.flange_t),
        "bolt bearing on aluminum MPa": f_bolt / (4 * p.gear_plates * p.plate),
    }


def drawing(hub, path: Path, p: HubParams | None = None):
    import cadquery as cq
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    p = p or HubParams()
    half = hub.intersect(cq.Workplane("XY").box(200, 200, 0.01))  # thin slice at z = 0
    fig, ax = plt.subplots(figsize=(8, 5))
    for e in half.edges().vals():
        pts = [e.positionAt(t) for t in [i / 30 for i in range(31)]]
        if all(abs(v.z) < 0.02 for v in pts):
            ax.plot([v.x for v in pts], [v.y for v in pts], "k-", lw=0.8)
    xg0, xg1 = p.x_open, p.x_flange0
    for s in (1, -1):
        ax.add_patch(plt.Rectangle((xg0, s * p.gear_bore / 2), xg1 - xg0, s * 30,
                                   fc="0.85", ec="0.5", lw=0.6))
    ax.annotate("97T gear plates (3)", (xg0 + 1, 40), fontsize=8)
    ax.annotate("motor spline enters here", (p.x_open - 1, -8), (p.x_open - 30, -45),
                fontsize=8, arrowprops=dict(arrowstyle="->"))
    if p.bearing_count:
        ax.annotate("2 x 608 on stationary 8 mm rod", (p.x_end - 7, 6), (p.x_end - 25, 48),
                    fontsize=8, arrowprops=dict(arrowstyle="->"))
    ax.annotate("6 x M4 through flange and plates", (xg1 + 3, p.bolt_circle / 2),
                (xg1 + 15, 55), fontsize=8, arrowprops=dict(arrowstyle="->"))
    ax.set_aspect("equal"); ax.set_xlim(-30, 75); ax.set_ylim(-60, 65)
    ax.set_xlabel("x, mm (axis; socket mouth at x = 3)"); ax.grid(alpha=0.2)
    ax.set_title("Generator gear hub, section through the axis")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


if __name__ == "__main__":
    import cadquery as cq
    p = HubParams()
    hub = build_hub(p)
    cq.exporters.export(hub, str(ROOT / "cad" / "archive" / "spline-hub" / "spline_hub.step"))
    drawing(hub, ROOT / "cad" / "archive" / "spline-hub" / "spline_hub.png", p)
    print(f"hub length {p.x_end - p.x_open:.1f} mm, volume {hub.val().Volume()/1000:.1f} cm3")
    for k, v in torque_check(p=p).items():
        print(f"  {k:36s} {v:.1f}")
