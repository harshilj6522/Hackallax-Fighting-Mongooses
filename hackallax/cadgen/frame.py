"""Frame plates for the engine on the dyno: mount plate, housing gear-side wall, far wall,
and an axial stack-up that checks the spline hub clears the buckets.

The dyno spline points at the engine and sticks out 33 mm, and the gear hub that rides on it
sits on the motor axis, only `centers` mm from the wheel axis. For 16/97 that is 113 mm, less
than the bucket tip radius plus the hub radius, so the hub and the buckets must not overlap
axially. The wheel therefore sits beyond the end of the hub, and the pinion reaches back to
the gear plane on a tube from the wheel hub.

All plates share one 2-D frame: motor axis at the origin, wheel axis at (-centers, 0), seen
from the motor. Axial positions are from the dyno face, positive toward the engine. mm.

    python -m hackallax.cadgen.frame
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Frame:
    centers: float = 117.26         # 19/98 module 2 with +0.13 total profile shift
    gear_od: float = 200.0
    pinion_od: float = 43.0
    plate: float = 3.175
    gap_plate_hub: float = 2.5      # dyno-side plate to hub mouth; pinion face clears the plate
    gear_stack: float = 3 * 3.175
    pinion_stack: float = 4 * 3.175
    hub_len: float = 34.0           # socket 32 deep + 2 mm floor, no bearing end
    hub_r: float = 36.0             # flange radius (72 mm OD)
    clear: float = 3.0              # hub end to housing wall
    wall_gap: float = 15.0          # housing wall to bucket edge (exhaust room, a guess)
    bucket_half: float = 14.0
    tip_r: float = 108.75
    band_r: float = 117.0           # containment band outer radius (a guess)
    wall_r: float = 130.0           # housing walls around the wheel axis
    spline_len: float = 33.0
    # standoffs between the mount plate and the housing gear-side wall: outside the gear's
    # swept circle, inside both plates, clear of the pinion and of a rod holder at the axis
    standoffs: tuple = ((-40.0, 103.0), (-40.0, -103.0), (-175.0, 45.0), (-175.0, -45.0))
    standoff_d: float = 5.5
    lug_r: float = 11.0
    pinion_tube_hole: float = 32.0  # in the housing wall, for the tube carrying the pinion
    rod_hole: float = 8.0
    spline_hole: float = 38.0
    m5_slot: float = 2.0

    # axial stack, from the dyno face
    @property
    def hub_mouth(self): return self.plate + self.gap_plate_hub
    @property
    def gear_plane(self): return self.hub_mouth + self.gear_stack / 2
    @property
    def hub_end(self): return self.hub_mouth + self.hub_len
    @property
    def wall_in(self): return self.hub_end + self.clear
    @property
    def bucket_in(self): return self.wall_in + self.plate + self.wall_gap
    @property
    def mid_plane(self): return self.bucket_in + self.bucket_half
    @property
    def far_wall_in(self): return self.mid_plane + self.bucket_half + self.wall_gap
    @property
    def pinion_faces(self):
        return self.gear_plane - self.pinion_stack / 2, self.gear_plane + self.pinion_stack / 2
    @property
    def standoff_len(self): return self.wall_in - self.plate

    def radial_overlap(self) -> float:
        """How far the hub reaches inside the bucket tip circle (positive = would collide
        if they shared an axial range)."""
        return self.tip_r - (self.centers - self.hub_r)

    def checks(self) -> dict:
        d = {
            "hub end from dyno face": self.hub_end,
            "spline tip from dyno face": self.spline_len,
            "housing wall inner face": self.wall_in,
            "bucket inner edge": self.bucket_in,
            "wheel mid-plane": self.mid_plane,
            "far wall inner face": self.far_wall_in,
            "pinion faces": self.pinion_faces,
            "pinion overhang from wheel mid-plane": self.mid_plane - self.gear_plane,
            "standoff length": self.standoff_len,
            "hub reach inside tip circle": self.radial_overlap(),
            "spline engaged": self.spline_len - 1.0 - self.hub_mouth,
        }
        for x, y in self.standoffs:
            d[f"standoff ({x:.0f},{y:.0f}) to gear rim"] = math.hypot(x, y) - self.gear_od / 2
            d[f"standoff ({x:.0f},{y:.0f}) to pinion rim"] = math.hypot(x + self.centers, y) - self.pinion_od / 2
        return d


def _lugs(wp, f: Frame, pts):
    import cadquery as cq
    for x, y in pts:
        wp = wp.union(cq.Workplane("XY").center(x, y).circle(f.lug_r).extrude(f.plate))
    return wp


def _hull_web(f: Frame, r1, r2):
    import cadquery as cq
    a = math.asin((r1 - r2) / f.centers)
    pts = [(-f.centers - r2 * math.sin(a), r2 * math.cos(a)), (-r1 * math.sin(a), r1 * math.cos(a)),
           (-r1 * math.sin(a), -r1 * math.cos(a)), (-f.centers - r2 * math.sin(a), -r2 * math.cos(a))]
    return cq.Workplane("XY").polyline(pts).close().extrude(f.plate)


def mount_plate(f: Frame):
    """Bolts to the dyno face (four M5 on 130 mm, slotted along the line of centers)."""
    import cadquery as cq
    p = (cq.Workplane("XY").circle(92).extrude(f.plate)
         .union(cq.Workplane("XY").center(-f.centers, 0).circle(75).extrude(f.plate))
         .union(_hull_web(f, 92, 75)))
    for x, y in f.standoffs:  # arms out to each standoff
        ang = math.degrees(math.atan2(y, x + (f.centers if x < -f.centers else 0)))
        cx = -f.centers if x < -f.centers else 0.0
        r0 = 60.0
        r1 = math.hypot(x - cx, y)
        rm = (r0 + r1) / 2
        p = p.union(cq.Workplane("XY").center(cx + rm * math.cos(math.radians(ang)), rm * math.sin(math.radians(ang)))
                    .slot2D(r1 - r0 + 2 * f.lug_r, 2 * f.lug_r, ang).extrude(f.plate))
    p = p.cut(cq.Workplane("XY").circle(f.spline_hole / 2).extrude(f.plate))
    p = p.cut(cq.Workplane("XY").center(-f.centers, 0).circle(f.rod_hole / 2).extrude(f.plate))
    for x, y in ((65, 0), (-65, 0), (0, 65), (0, -65)):
        p = p.cut(cq.Workplane("XY").center(x, y).slot2D(5.5 + f.m5_slot, 5.5, 0).extrude(f.plate))
    for x, y in f.standoffs:
        p = p.cut(cq.Workplane("XY").center(x, y).circle(f.standoff_d / 2).extrude(f.plate))
    return p


def gear_wall(f: Frame):
    """Housing wall on the gear side. The pinion tube passes through it."""
    import cadquery as cq
    w = cq.Workplane("XY").center(-f.centers, 0).circle(f.wall_r).extrude(f.plate)
    w = _lugs(w, f, f.standoffs)
    w = w.cut(cq.Workplane("XY").center(-f.centers, 0).circle(f.pinion_tube_hole / 2).extrude(f.plate))
    for x, y in f.standoffs:
        w = w.cut(cq.Workplane("XY").center(x, y).circle(f.standoff_d / 2).extrude(f.plate))
    return w


def far_wall(f: Frame):
    """Housing wall on the far side; the rod holder bolts to its outer face."""
    import cadquery as cq
    w = cq.Workplane("XY").center(-f.centers, 0).circle(f.wall_r).extrude(f.plate)
    return w.cut(cq.Workplane("XY").center(-f.centers, 0).circle(f.rod_hole / 2).extrude(f.plate))


def stack_drawing(f: Frame, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    fig, ax = plt.subplots(figsize=(10, 7))
    R = lambda z0, z1, r0, r1, **k: ax.add_patch(Rectangle((z0, r0), z1 - z0, r1 - r0, **k))
    # radial coordinate: distance from the wheel axis, motor axis at +centers
    C = f.centers
    R(-40, 0, C - 75, C + 75, fc="0.8", ec="k", lw=0.6); ax.text(-38, C + 60, "dyno face", fontsize=8)
    R(0, f.plate, C - 92, C + 92, fc="silver", ec="k", lw=0.6)
    R(0, f.plate, -75, 75, fc="silver", ec="k", lw=0.6)
    ax.text(0.5, C + 96, "mount plate", fontsize=8)
    R(0, f.spline_len, C - 16, C + 16, fc="none", ec="b", lw=0.8, ls="--"); ax.text(4, C + 2, "spline", fontsize=7, color="b")
    R(f.hub_mouth, f.hub_end, C - 23, C + 23, fc="none", ec="k", lw=1.0)
    R(f.hub_mouth + f.gear_stack, f.hub_mouth + f.gear_stack + 6, C - f.hub_r, C + f.hub_r, fc="none", ec="k", lw=1.0)
    ax.text(f.hub_mouth + 14, C + 26, "gear hub (SLS PA12)", fontsize=8)
    R(f.hub_mouth, f.hub_mouth + f.gear_stack, C - f.gear_od / 2, C - 23, fc="tab:green", alpha=0.4)
    R(f.hub_mouth, f.hub_mouth + f.gear_stack, C + 23, C + f.gear_od / 2, fc="tab:green", alpha=0.4)
    ax.text(f.hub_mouth - 1, C - f.gear_od / 2 - 7, "97T gear", fontsize=8, color="g")
    p0, p1 = f.pinion_faces
    R(p0, p1, -f.pinion_od / 2, f.pinion_od / 2, fc="tab:orange", alpha=0.6); ax.text(p0, -30, "16T pinion", fontsize=8)
    R(p1, f.mid_plane, -13, 13, fc="none", ec="tab:orange", lw=1.0); ax.text(p1 + 30, -20, "pinion tube from wheel hub", fontsize=8)
    R(f.wall_in, f.wall_in + f.plate, -f.wall_r, f.wall_r, fc="silver", ec="k", lw=0.6)
    ax.text(f.wall_in - 2, -f.wall_r - 8, "housing wall", fontsize=8)
    R(f.far_wall_in, f.far_wall_in + f.plate, -f.wall_r, f.wall_r, fc="silver", ec="k", lw=0.6)
    ax.text(f.far_wall_in - 4, -f.wall_r - 8, "far wall", fontsize=8)
    R(f.bucket_in, f.bucket_in + 2 * f.bucket_half, 89, f.tip_r, fc="tab:blue", alpha=0.4)
    R(f.bucket_in, f.bucket_in + 2 * f.bucket_half, -f.tip_r, -89, fc="tab:blue", alpha=0.4)
    R(f.mid_plane - 1.6, f.mid_plane + 1.6, -89, 89, fc="silver", ec="k", lw=0.5)
    ax.text(f.bucket_in, f.tip_r + 3, "buckets", fontsize=8, color="tab:blue")
    R(f.wall_in + f.plate, f.far_wall_in, f.band_r - 3.2, f.band_r, fc="0.5")
    R(f.wall_in + f.plate, f.far_wall_in, -f.band_r, -f.band_r + 3.2, fc="0.5")
    R(f.plate, f.wall_in, -f.standoffs[2][1] - 3, -f.standoffs[2][1] + 3, fc="none", ec="purple", lw=0.8)
    ax.text(f.plate + 4, -f.standoffs[2][1] + 5, f"standoff {f.standoff_len:.1f} mm", fontsize=7, color="purple")
    ax.plot([-45, f.far_wall_in + 30], [0, 0], "k-.", lw=0.5); ax.text(f.far_wall_in + 6, 2, "wheel axis", fontsize=8)
    ax.plot([-45, f.hub_end + 20], [C, C], "k-.", lw=0.5); ax.text(-38, C + 2, "motor axis", fontsize=8)
    ax.plot([-45, f.far_wall_in + 30], [C - f.hub_r, C - f.hub_r], ":", color="r", lw=0.6)
    ax.annotate(f"hub bottom edge is {f.radial_overlap():.0f} mm inside the bucket tip circle,\n"
                f"so the wheel starts {f.bucket_in - f.hub_end:.0f} mm past the hub end",
                (f.hub_end, C - f.hub_r), (f.hub_end + 8, C - 60), fontsize=8, color="r",
                arrowprops=dict(arrowstyle="->", color="r"))
    ax.set_aspect("equal"); ax.set_xlim(-45, f.far_wall_in + 40); ax.set_ylim(-150, C + 110)
    ax.set_xlabel("axial distance from the dyno face, mm"); ax.set_ylabel("distance from wheel axis, mm")
    ax.set_title("Engine on the dyno: axial stack, 19/98 gears (section through both axes)")
    ax.grid(alpha=0.2); fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def plates_drawing(f: Frame, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    fig, axs = plt.subplots(1, 2, figsize=(13, 6))
    th = np.linspace(0, 2 * np.pi, 200)
    for ax, (name, solid) in zip(axs, (("mount plate (on the dyno face)", mount_plate(f)),
                                       ("housing gear-side wall", gear_wall(f)))):
        for e in solid.faces(">Z").val().Edges():
            pts = [e.positionAt(t / 40) for t in range(41)]
            ax.plot([v.x for v in pts], [v.y for v in pts], "k-", lw=0.8)
        ax.plot(f.gear_od / 2 * np.cos(th), f.gear_od / 2 * np.sin(th), "g:", lw=0.6, label="97T gear OD")
        ax.plot(75 * np.cos(th), 75 * np.sin(th), "b--", lw=0.6, label="dyno face")
        ax.plot(-f.centers + f.band_r * np.cos(th), f.band_r * np.sin(th), color="0.5", lw=0.6, label="band")
        ax.set_aspect("equal"); ax.grid(alpha=0.2); ax.set_title(name, fontsize=10)
        ax.legend(fontsize=7, loc="lower right")
    fig.suptitle("Seen from the motor; motor axis at (0, 0), wheel axis at (-113, 0)")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


if __name__ == "__main__":
    import cadquery as cq
    f = Frame()
    out = ROOT / "cad" / "archive" / "frame"  # superseded by the housing and gearbox plate in cad/final
    for name, fn in (("mount_plate", mount_plate), ("housing_gear_wall", gear_wall), ("housing_far_wall", far_wall)):
        s = fn(f)
        cq.exporters.export(s, str(out / f"{name}.step"))
        cq.exporters.export(s.section(f.plate / 2), str(out / f"{name}.dxf"))
    stack_drawing(f, out / "engine_stack.png")
    plates_drawing(f, out / "frame_plates.png")
    for k, v in f.checks().items():
        print(f"  {k:40s} {v if isinstance(v, tuple) else round(v, 1)}")
