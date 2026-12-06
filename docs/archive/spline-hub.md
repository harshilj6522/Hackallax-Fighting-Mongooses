# Generator gear hub and motor mount

> Archived 2026-12-06. The printed spline hub is superseded: the final CAD (`cad/final/`) keys the 98T gear on the dyno spline with two gear connectors. The hub files are in `cad/archive/spline-hub/`.

The dyno motor ends in the organizers' male spline (`cad/dyno/Spline_Geometry.step`). The 97-tooth gear has to turn it. `hackallax/cadgen/spline_hub.py` builds a printed hub that carries the organizers' female socket unchanged (it subtracts their socket's inner space, so their 0.25 mm per-face clearance carries over), a flange that the gear plates bolt to, and two 608 pockets. Run `python -m hackallax.cadgen.spline_hub` to rebuild `cad/spline_hub.step` and `cad/spline_hub.png`.

## Torque path

Motor spline, then printed socket, then six M4 bolts, then the aluminum gear plates. The 8 mm rod sits in the two 608s at the outer end and only holds the hub on its axis. It never carries torque, so there is nothing to grip on the rod: no set screw, flat or pin. The set collars on the rod just stop it sliding axially in its holders.

A set screw or clamp collar driving plastic would not work well. A set screw into a round hardened linear rod holds maybe 1 to 2 N m in metal, and in plastic the seat creeps and the hub slips. The design avoids the problem by keeping the rod stationary.

## Loads

The generator torque at the best 1 s is about 6.4 N m: Kt 0.682 N m/A times 8.6 A plus the 0.48 N m no-load torque (Baldor values from `electronics`, not measured). The 6:1 gear ratio is why it is this small; the wheel side sees about 1 N m.

| Check at 6.4 N m | Value | Notes |
| --- | --- | --- |
| Spline flank pressure | 4.0 MPa | Assumes only 2 of the 6 teeth bear, because of the clearance and print error (a guess), 1.75 mm flank by 30 mm |
| Bolt force | 74 N | 3 of the 6 bolts share it, on a 58 mm circle |
| Bolt bearing on the 6 mm plastic flange | 3.1 MPa | |
| Bolt bearing on 3 aluminum plates | 1.9 MPa | |
| Radial load from the mesh | about 60 N | Same tooth force as on the pinion; goes into the 608s and the motor spline |

SLS PA12 has a tensile strength of about 45 to 48 MPa (unverified), so the spline flanks run at about a tenth of that even with only two teeth bearing. Creep over a 30 s run at 4 MPa is negligible.

## Material

SLS PA12 is the first choice. It is close to isotropic, holds the spline flanks accurately with no layer seams, and the hub is small. PA6-CF on the H2S also works if printed with the axis vertical, so the tooth flanks lie in the layer plane; dry it first. PLA would hold the stresses but creeps around the bolts and softens near 55 C.

Check the socket on the real motor spline before the run. If the printer runs the socket tight, the organizers' note says to adjust for it: scale the socket out a little rather than sanding flanks unevenly.

## Geometry

- Body 46 mm OD, 34 mm long, socket 32 mm deep from the mouth at x = 3 (the file's coordinates).
- The gear plates (3 x 3.175 mm) sit on a 46 mm pilot against the flange, so the gear's centre hole is cut at 46 mm (with kerf compensation).
- Flange 72 mm OD, 6 mm thick, six 4.4 mm holes on a 58 mm circle. Use M4 bolts with washers and nyloc nuts on the flange side, snug.
- Two 608 pockets at the outer end are optional (`bearing_count`), off by default because they lengthen the hub by 18 mm and the hub already sits inside the bucket tip circle (`docs/frame.md`).
- About 71 cm³ of plastic.

## Is the rod needed

The motor's spline can carry the hub by itself, but with 0.25 mm of clearance the hub can shift that much sideways, which changes the gear backlash by about 0.2 mm. The rod from the outer plate holds the hub on the motor axis and keeps backlash steady. That means two things set the axis, the rod and the motor; the spline clearance absorbs the difference as long as the rod hole is within about 0.25 mm of the motor centre. If the motor's position can't be held that closely, leave the rod out and let the hub ride on the spline.

## Motor mount

`cad/dyno/Motor_Mount_Geometry.step` is the organizers' dyno fixture for the small (Pittman) motors: a flat face 150 mm across with four M5 threaded inserts on a 130 mm bolt circle at 0, 90, 180 and 270 deg, and the spline centred, sticking out 33 mm. The engine bolts to that face; the team does not build a motor mount of its own for these motors.

The gear-bay outer plate is the mount plate; it is drawn with the housing walls and standoffs in `hackallax/cadgen/frame.py` and described in `docs/frame.md`. Its four M5 holes are slotted ±1 mm along the line of centers for backlash, and it carries the wheel-rod hole 113 mm away, cut in the same job. The plate and a 2.5 mm gap leave 26.3 mm of spline in the socket, which raises the flank pressure to about 4.6 MPa.

## Still unknown

- The team has confirmed all four dyno motors use the same spline and the same 130 mm M5 pattern.

- How the Baldor is mounted and at what shaft height. The spec only gives a mount for the small motors.
- Where the rod support goes. With the motor outboard of the outer plate and its spline pointing inward, the rod comes from the housing side, so it needs a bracket off the side wall coaxial with the motor.
