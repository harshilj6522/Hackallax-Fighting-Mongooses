"""Gear-bay outer plate that bolts straight onto the dyno motor face.

The organizers' Motor_Mount_Geometry.step gives the face: 150 mm across, four M5 threaded
inserts on a 130 mm bolt circle at 0/90/180/270 deg, spline centred and sticking out 33 mm.
That face is given for the small (Pittman) motors; the Baldor's mount is not in the spec.

The plate carries the motor pattern and the wheel-axis rod hole in one laser job, so the gear
center distance (113 mm for 16/97) is set by the cutter. The M5 holes are slotted along the
line of centers for backlash. Coordinates in mm, motor axis at the origin, wheel axis at
(-CENTERS, 0).

    python -m hackallax.cad.mount_plate   # writes cad/mount_plate.step, .dxf, .png
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class PlateParams:
    centers: float = 113.0       # 16/97, module 2
    thickness: float = 3.175
    motor_r: float = 92.0        # plate outline around the motor, past the 150 mm face
    wheel_r: float = 35.0        # plate outline around the wheel axis
    bolt_circle: float = 130.0
    m5_clear: float = 5.5
    slot: float = 2.0            # total slot travel along the line of centers (+-1 mm)
    spline_hole: float = 38.0    # spline is 32 mm major; the hub sits on the far side
    rod_hole: float = 8.0        # wheel rod; ream to fit or use for a holder spigot
    # Standoffs to the housing wall must stay outside the gear's swept circle (99 mm OD radius
    # plus clearance) on the gear side, and outside the 150 mm dyno face on the motor side.
    standoff_holes: tuple = ((-113.0, 28.0), (-113.0, -28.0), (70.0, 85.0), (70.0, -85.0))
    lug_r: float = 11.0
    standoff_d: float = 5.5      # M5 standoffs to the housing side wall
    gap_to_hub: float = 1.0      # plate to hub mouth


def build_plate(p: PlateParams | None = None):
    import cadquery as cq
    p = p or PlateParams()
    a = cq.Workplane("XY").circle(p.motor_r).extrude(p.thickness)
    b = cq.Workplane("XY").center(-p.centers, 0).circle(p.wheel_r).extrude(p.thickness)
    web = cq.Workplane("XY").polyline([(0, p.motor_r), (-p.centers, p.wheel_r),
                                       (-p.centers, -p.wheel_r), (0, -p.motor_r)]).close().extrude(p.thickness)
    plate = a.union(b).union(web)
    for x, y in p.standoff_holes[2:]:  # lugs carry the motor-end standoffs past the gear rim
        lug = cq.Workplane("XY").center(x, y).circle(p.lug_r).extrude(p.thickness)
        import math
        ang = math.degrees(math.atan2(y, x))
        r_lug = math.hypot(x, y)
        r_in = p.motor_r - 8.0
        rm = (r_in + r_lug) / 2
        neck = (cq.Workplane("XY").center(rm * math.cos(math.radians(ang)), rm * math.sin(math.radians(ang)))
                .slot2D(r_lug - r_in + 2 * p.lug_r, 2 * p.lug_r, ang).extrude(p.thickness))
        plate = plate.union(lug).union(neck)
    plate = plate.faces(">Z").workplane().hole(p.spline_hole)
    plate = plate.cut(cq.Workplane("XY").center(-p.centers, 0).circle(p.rod_hole / 2).extrude(p.thickness))
    r = p.bolt_circle / 2
    for x, y in ((r, 0), (-r, 0), (0, r), (0, -r)):
        plate = plate.cut(cq.Workplane("XY").center(x, y)
                          .slot2D(p.m5_clear + p.slot, p.m5_clear, 0).extrude(p.thickness))
    for x, y in p.standoff_holes:
        plate = plate.cut(cq.Workplane("XY").center(x, y).circle(p.standoff_d / 2).extrude(p.thickness))
    return plate


def drawing(plate, path: Path, p: PlateParams | None = None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    p = p or PlateParams()
    fig, ax = plt.subplots(figsize=(9, 6))
    top = plate.faces(">Z").val()
    for e in top.Edges():
        pts = [e.positionAt(t / 40) for t in range(41)]
        ax.plot([v.x for v in pts], [v.y for v in pts], "k-", lw=0.8)
    th = __import__("numpy").linspace(0, 6.2832, 200)
    import numpy as np
    ax.plot(75 * np.cos(th), 75 * np.sin(th), "b--", lw=0.6, label="dyno face, 150 mm")
    ax.plot(97 * np.cos(th), 97 * np.sin(th), "g:", lw=0.6, label="97T gear pitch circle (other side)")
    ax.plot(-p.centers + 16 * np.cos(th), 16 * np.sin(th), "g:", lw=0.6)
    ax.annotate("motor / spline axis", (0, 0), (10, 30), fontsize=8, arrowprops=dict(arrowstyle="->"))
    ax.annotate(f"wheel rod, {p.centers:.0f} mm centers", (-p.centers, 0), (-p.centers + 5, -50),
                fontsize=8, arrowprops=dict(arrowstyle="->"))
    ax.annotate("M5 slots on 130 BC, +-1 mm along centers", (65, 0), (40, 92), fontsize=8,
                arrowprops=dict(arrowstyle="->"))
    ax.set_aspect("equal"); ax.legend(loc="lower left", fontsize=8); ax.grid(alpha=0.2)
    ax.set_title("Gear-bay plate on the dyno motor face (seen from the motor)")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


if __name__ == "__main__":
    import cadquery as cq
    p = PlateParams()
    plate = build_plate(p)
    cq.exporters.export(plate, str(ROOT / "cad" / "mount_plate.step"))
    cq.exporters.export(plate.section(p.thickness / 2),
                        str(ROOT / "cad" / "mount_plate.dxf"))
    drawing(plate, ROOT / "cad" / "mount_plate.png", p)
    engaged = 33.0 - 1.0 - p.thickness - p.gap_to_hub  # spline length minus taper, plate, gap
    print(f"spline engagement in the hub socket: {engaged:.1f} mm of 32")
