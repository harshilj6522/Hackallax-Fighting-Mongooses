# Gear drive

No belt is available, so the wheel drives the generator through spur gears laser cut from the 1/8 in (3.175 mm) aluminum sheet and stacked into plates. The numbers here come from `python -m hackallax.gears` and `python -m hackallax.generator`.

## Direction and ratio

The drive is a step-down. The pinion bolts to the wheel hub, the gear sits on the generator, and ratio = wheel rpm / generator rpm = gear teeth / pinion teeth. This matches how the old belt ratio was used, where a higher ratio let the wheel spin faster. `simulate` uses it this way: `load_config` sets the wheel-to-generator ratio to z_gear / z_pinion.

## Load case

All checks use 822 W of shaft power at 8,700 rpm on the wheel. That is the 740 W best 1 s from the 5:1 belt run divided by 0.9, the efficiency assumed for the old drive and generator together. The pinion torque is 0.90 N m.

## Pairs

The final pair is 19/98 (5.16:1) at 117.26 mm working centers, from the team's Fusion design in `cad/final/gears/`. The table below is the earlier comparison; README's design log has the 19/98 numbers and the load it needs.

Module 2, 20 deg pressure angle, full-depth teeth. The pinion root has to be at least about 24.4 mm to clear the hub bolts. Checked at 822 W and 8,700 rpm.

| Pair | Ratio | Plates | Centers | Pinion OD / root | Gear OD | Pitch speed | Lewis stress | Pinion margin | Contact stress | Mesh loss | Bearing load |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 19/98, baseline | 5.16:1 | 4+3 | 117 mm (117.26 with the +0.25 / -0.12 shift) | 42 / 33 mm (43.0 / 34.0 shifted) | 200 mm | 17.3 m/s | 40 MPa | +143% | 283 MPa | 2.9% | 51 N |
| 15/98, previous baseline | 6.53:1 | 4+3 | 113 mm | 34 / 25 mm | 200 mm | 13.7 m/s | 45 MPa | +116% | 319 MPa | 3.5% | 64 N |
| 16/97, earlier baseline | 6.06:1 | 4+3 | 113 mm | 36 / 27 mm | 198 mm | 14.6 m/s | 43 MPa | +123% | 309 MPa | 3.3% | 60 N |
| 16/96, previous baseline | 6:1 | 3+3 | 112 mm | 36 / 27 mm | 196 mm | 14.6 m/s | 58 MPa | +67% | 309 MPa | 3.3% | 60 N |
| 17/103 | 6.06:1 | 4+3 | 120 mm | 38 / 29 mm | 210 mm | 15.5 m/s | 42 MPa | +130% | 298 MPa | 3.1% | 56 N |
| 17/86, 5:1 fallback | 5.06:1 | 4+3 | 103 mm | 38 / 29 mm | 176 mm | 15.5 m/s | 42 MPa | +130% | 302 MPa | 3.2% | 56 N |
| 18/30, faster motor only | 5:3 | 3+3 | 48 mm | 40 / 31 mm | 64 mm | 16.4 m/s | 54 MPa | +78% | 338 MPa | 3.8% | 53 N |
| 30/50, faster motor only | 5:3 | 3+3 | 80 mm | 64 / 55 mm | 104 mm | 27.3 m/s | 44 MPa | +120% | 254 MPa | 2.4% | 32 N |

Why 19/98: the pinion bolts to a second wheel flange outside the housing wall, a copy of the main CAD's `wheelFlange` with a 32 mm disc. The pinion root has to clear that disc, and 19T with a +0.25 shift (34.0 mm root) is the smallest module 2 pinion that does. Keeping the 98T gear holds the frame size; the cost is the lower ratio, 447 W average against 496 W for 15/98. 19 and 98 share no factor, so wear spreads over every tooth pair. `gears.py` ignores profile shift, so the shifted diameters and the 117.26 mm centers come from `cad/final/gears/README.md`. The 19/98 and 15/98 rows use this page's 8,700 rpm load case; the README quotes 7,620 rpm.

Why 16/97 on 4+3 (earlier):

- 97 is prime, so every pinion tooth meets every gear tooth in turn and wear spreads evenly. 16/96 brings the same tooth pairs back together every revolution of the gear. The ratio is 1% above 6:1, which changes the run by about 2 W.
- The pinion is the weaker gear (fewer teeth, smaller Lewis factor), so it gets the fourth plate. That takes its margin from +67% to +123%. The gear stays at 3 plates with +151%.
- 16 teeth at 20 deg undercut slightly (the limit is about 17). Shift the profile +0.1 module on the pinion and -0.1 on the gear, which keeps the 113 mm centers. 17/103 avoids the shift but makes the gear 210 mm across.
- 18/30 and 30/50 only suit a motor of about 25 V/krpm. The Baldor is 71.5 V/krpm, so they stay in the table for reference.

## Assumptions

- Lewis bending with the Barth "cast" velocity factor Kv = (3.05 + V) / 3.05, which is 5.8 to 6.4 here. That is conservative for laser-cut flanks, but cut edges have a heat-affected skin and some taper.
- The allowable bending stress is 96.5 MPa, the 6061-T6 fatigue strength. The sheet alloy has not been confirmed. 5052-H32 has lower yield (about 193 MPa against 276 MPa), so its flanks would wear faster, but its fatigue strength is commonly listed near 117 MPa (not checked), which would not reduce the bending margin. Find out which alloy the sheet is.
- Contact stress uses the Shigley form with E = 69 GPa and the same Kv. 310 to 410 MPa is above aluminum's yield, so the flanks will wear. At 8,700 rpm the pinion turns about 145 times a second, so each tooth sees at most about 4,400 load cycles in a 30 s run. Over a handful of test runs that is a wear issue more than a fatigue one. Grease the mesh and look at the flanks after each run.
- The mesh loss comes from Buckingham's sliding-loss formula with a friction coefficient of 0.17. The 0.17 is a guess for greased aluminum on aluminum, chosen to match last session's 3.4% and 3.8%. Loss scales linearly with it, so 0.10 would give about 2.0% and 2.2%.
- The tooth force (tangential / cos 20 deg) replaces belt tension as the largest load on the 608s.

## Matching to the generator

A brushed DC generator on a resistive load looks like viscous drag at the wheel, b = Ke² / (N² (Rw + RL)). To hold 8,700 rpm at 822 W the drive needs b of about 9.9e-4 N m s. Any combination of ratio and load that gives this drag holds the same wheel speed. What changes is how much power is lost in the winding, RL / (Rw + RL).

Example motors. These are typical values for each class of motor and have not been measured.

| Motor | Ke | Rw | Usable ratios |
| --- | --- | --- | --- |
| Treadmill-class, 90 to 130 VDC | 26 V/krpm | 1.5 ohm | 1.3 to 2.0:1 |
| 24 V scooter | 8 V/krpm | 0.3 ohm | none |
| 12 V hobby | 1.5 V/krpm | 0.5 ohm | none |

The window allows up to 6,700 rpm (treadmill), stays inside the voltage and current limits, and needs at least 90% electrical efficiency. The treadmill-class motor on 18/30:

- Matched without the mesh loss: 20.9 ohm load, 5,220 rpm, 135 V EMF, 6.1 A, 93% efficient.
- Matched including the 3.8% mesh loss: 21.8 ohm load, 5,220 rpm, 135.7 V EMF, 127 V at the load, 5.8 A, 94% efficient, about 740 W into the load.

At 5:1 the same motor needs a 1 ohm load and runs at 40%. The 5:1 pair only makes sense for a motor of about 75 V/krpm or more. That is what `simulate`'s placeholder generator works out to with a 20 ohm load and a guessed 1 ohm winding.

## Full simulated runs

With the gear mesh loss in `simulate`, the Baldor 2 hp dyno motor, nominal windage and the shroud on:

| Drive | Load | 30 s average | Best 1 s | Wheel / generator rpm | Peak current |
| --- | --- | --- | --- | --- | --- |
| 16/97 (6.06:1), 4+3, baseline | 10 ohm | 487 W | 733 W | about 7,550 / 1,245 | 8.6 A |
| 16/96 (6:1), 3+3 | 10 ohm | 485 W | 731 W | 7,530 / 1,255 | 8.6 A |
| 16/96, low windage | 10 ohm | 556 W | 849 W | 8,114 / 1,352 | 9.2 A |
| 17/86 (5.06:1), 4+3 | 10 ohm | 438 W | 671 W | about 6,050 / 1,195 | 8.1 A |
| 17/86 (5.06:1), 4+3 | 20 ohm | 493 W | 736 W | about 8,700 / 1,720 | 6.1 A |
| 5:1 belt, old model | 20 ohm | 495 W | 739 W | 8,710 / 1,742 | 6.1 A |

All gear rows use the 0.17 friction guess for the mesh loss. With the one 10 ohm resistor the electronics plan uses, 6:1 is about 50 W better than 5:1 on the run average, so the baseline stays near 6:1. 5:1 only catches up with a 20 ohm load. Rows marked "about" give rpm scaled from the 16/96 and 16/80 runs, not read from the simulation.

The challenge requires one of the four dyno motors, so the treadmill, scooter and hobby examples above are model examples only.

## Layout

The stack below is superseded by `docs/archive/frame.md`. On the dyno the gear hub sits inside the bucket tip circle, so the wheel moves out to a mid-plane about 64 mm from the pinion, and the pinion is carried on a tube.

The gears sit in a gear bay outside one side wall of the housing. Inside, they would sit in the bucket exhaust and add windage.

Stack from the wheel mid-plane outward on the gear side (gaps are guesses):

| Item | Thickness | Outer face from mid-plane |
| --- | --- | --- |
| Bucket half-width | 14 mm | 14 mm |
| Gap to side wall, room for exhaust | 15 mm | 29 mm |
| Side wall, 1/8 in aluminum | 3.2 mm | 32 mm |
| Gap to pinion | 2 mm | 34 mm |
| Pinion, 4 plates | 12.7 mm | 47 mm |
| Gap to outer plate | 5 mm | 52 mm |

The pinion center plane is about 41 mm from the wheel mid-plane, and the inner face of the outer plate is about 52 mm out.

Mounting:

- The wheel hub passes through a clearance hole in the gear-side wall. The pinion bolts to the hub end from outside, so the wheel goes in first and the pinion after.
- The outer plate stands off the side wall on spacers. It carries the gear-side rod support and the generator face, cut in the same laser job, which fixes the center distance to the laser's accuracy (about 0.1 mm, a guess). Slot the generator holes about ±1 mm along the line of centers. At 20 deg a 0.2 mm change in centers changes backlash by about 0.15 mm; aim for 0.1 to 0.15 mm.
- The far rod support goes on the other wall. The two rod holes must be coaxial, so assemble with the rod in place before tightening the spacers.
- The generator sits outboard of the outer plate with its shaft through it and the gear on the shaft end. Its free shaft length has to reach the gear plane, about 11 mm inside the plate. Not yet measured.
- The plate face only locates the motor. The Baldor's weight goes into a cradle down to the base; 1/8 in plate can't carry it.
- The outer plate also guards the mesh.
- Put the generator downstream of the wheel, at about 3 o'clock with the jet running left to right along the bottom. The exhaust zone is low and back toward the nozzle, so the gear bay stays out of it.

Size checks, with the containment band at about 117 mm outer radius (a guess):

- 16/97 at 113 mm centers puts the gear rim 212 mm from the wheel axis, about 95 mm past the band. The outer plate becomes roughly 250 x 220 mm, larger than the housing face. 17/86 would save about 20 mm.
- The motor body only clears the rod support on the outer face if its radius is below the 113 mm centers minus the holder half-width (about 21 mm for an SK8, check yours), so up to about 180 mm diameter. The Baldor's frame size has not been measured.
- Rod: 60 N at the pinion, about 125 mm between supports (a guess), 8 mm rod gives about 32 MPa bending and 0.05 mm deflection.

## Build notes

- Cut both gears in the same job, from the same sheet. Deburr the flanks with a file and keep the tooth profile.
- Pin or bolt the plates through at least three holes so the stack can't shear apart. Glue alone is not enough.
- Set the center distance with the slotted generator holes for 0.1 to 0.15 mm backlash.
- Fix the load resistor to the generator terminals before any air run. If the gear strips or the circuit opens, the wheel runs away toward about 15,300 rpm.
- A PA6-CF printed gear is a fallback only. At 54 to 81 MPa bending it has no margin.
