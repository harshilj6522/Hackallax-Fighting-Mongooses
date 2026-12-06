# Frame and brackets on the dyno

> Archived 2026-12-06. This frame (repo-generated plates and standoffs) is superseded by the housing and gearbox plate in the team CAD, `cad/final/` (mainAssmFINAL). Its plates are in `cad/archive/frame/`.

All four dyno motors share the same face: 150 mm across, four M5 threaded inserts on a 130 mm bolt circle at 90 deg spacing, and the 6-tooth spline in the centre sticking out 33 mm (`cad/dyno/Motor_Mount_Geometry.step`). The engine bolts to that face, so one mount plate fits whichever motor is used. The pinion is on the wheel axis and the 97-tooth gear is on the motor axis, 113 mm apart.

`python -m hackallax.cadgen.frame` writes the plates (`cad/archive/frame/mount_plate`, `cad/archive/frame/housing_gear_wall`, `cad/archive/frame/housing_far_wall`, each as STEP and DXF), the stack-up drawing `cad/archive/frame/engine_stack.png` and the plate outlines `cad/archive/frame/frame_plates.png`, and prints the clearance checks.

## The hub sits inside the wheel's circle

The gear hub on the spline is on the motor axis, 113 mm from the wheel axis. Its flange reaches 36 mm toward the wheel, so its edge is 77 mm from the wheel axis, 32 mm inside the 108.75 mm bucket tip circle. The hub and the buckets therefore cannot share any axial range. The layout from the last session had the wheel mid-plane 41 mm from the pinion, which would put the bucket edge right through the hub.

The fix is to put the wheel past the end of the hub and carry the pinion back to the gear plane on a tube from the wheel hub. The 4:1 option does not help: its centers are 81 mm, so the hub sits even further inside the wheel circle.

Axial stack, from the dyno face (gaps marked as guesses are guesses):

| Item | From | To |
| --- | --- | --- |
| Mount plate | 0 | 3.2 |
| Gap to hub mouth (keeps the pinion face 0.9 mm off the plate) | 3.2 | 5.7 |
| 97T gear plates on the hub | 5.7 | 15.2 |
| 16T pinion, 4 plates, same centre plane | 4.1 | 16.8 |
| Hub flange and body, end | | 39.7 |
| Clearance (a guess) | 39.7 | 42.7 |
| Housing gear-side wall | 42.7 | 45.9 |
| Exhaust gap (a guess) | 45.9 | 60.8 |
| Buckets, mid-plane at 74.8 | 60.8 | 88.8 |
| Exhaust gap | 88.8 | 103.8 |
| Far wall | 103.8 | 107.0 |

The spline engages 26.3 mm of the socket (33 mm less the 1 mm lead-in, the plate and the gap). That raises the flank pressure in `docs/spline-hub.md` from 4.0 to about 4.6 MPa, still low. The hub's optional 608 end is now off by default; it would add 18 mm and push the wheel out by the same amount.

## Bearings and the pinion tube

With the pinion 64 mm from the wheel mid-plane, put one 608 inside the pinion and the other in the wheel hub, so the rotor (wheel, tube, pinion) runs on two bearings about 65 mm apart instead of two side by side. The 60 N tooth force then goes into the bearing right under the pinion, and the wheel's weight into the other. The stationary 8 mm rod runs from a holder on the motor side of the mount plate to a holder on the far wall, about 125 mm, which the rod check in `docs/gears.md` already covers.

The tube carries about 1 N m (822 W at 8,700 rpm). A PA6-CF tube of 26 mm OD bolted to the wheel hub plates and to the pinion stack is far stronger than that needs; the housing wall has a 32 mm hole for it.

## Brackets

The brackets are the plates themselves plus four M5 standoffs, 39.5 mm long, between the mount plate and the housing gear-side wall.

- Two standoffs sit on lugs at (-40, ±103), 11.5 mm outside the 198 mm gear's swept circle, and two at (-175, ±45) on the far side of the wheel axis. None are inside the 150 mm dyno face, so no screw heads sit between the plate and the dyno.
- The housing walls are 260 mm discs around the wheel axis. The containment band (117 mm outer radius, a guess) runs between them, and the walls are joined by the band and its fasteners. The band and nozzle bracket holes are not drawn yet.
- The mount plate's M5 holes are slotted ±1 mm along the line of centers. Set backlash by sliding the whole engine on the dyno face before tightening.

## Holding the engine up

The engine can hang from the dyno face. Loads on the four M5 bolts are small: about 25 N each from the 6.4 N m generator torque on a 65 mm radius, plus the engine's weight (perhaps 2 to 3 kg, a guess) and the 12 N jet reaction on lever arms of about 75 to 110 mm. A foot under the far wall, slotted vertically, takes the weight off the bolts and stops the plate flexing. Its height depends on the dyno's shaft height, which is not known yet.

The motor body behind the face may be larger than the 150 mm face. The wheel-axis rod holder sits 113 mm from the motor axis on the motor side of the mount plate, so check it clears the motor frame (a Baldor 2 hp frame is not measured).

## 4:1 instead of 6:1

Full simulated runs with the Baldor 2 hp, nominal windage, shroud on, 16/65 gears (4.06:1, 81 mm centers, 134 mm gear OD):

| Drive | Load | 30 s average | Best 1 s | Peak wheel / motor rpm | Peak voltage / current |
| --- | --- | --- | --- | --- | --- |
| 16/97 (6:1), baseline | 10 ohm | 487 W | 733 W | 7,620 / 1,260 | 86 V / 8.6 A |
| 16/65 (4:1) | 10 ohm | 344 W | 536 W | 4,360 / 1,070 | 73 V / 7.3 A |
| 16/65 (4:1) | 20 ohm | 461 W | 704 W | 6,910 / 1,700 | 119 V / 5.9 A |
| 16/65 (4:1) | 23 ohm | 473 W | 719 W | 7,460 / 1,840 | 129 V / 5.6 A |

With the one 10 ohm resistor, 4:1 loses about 30% of the run average. The generator brakes the wheel too hard at that ratio and holds it at about half its best speed. Matching the drag needs RL + Rw to scale with 1/N², so 4:1 wants about 23 ohm; then it is only 3% behind 6:1. The gain from 4:1 is a smaller gear (134 mm against 198 mm) and plate. If the electronics side can supply about 20 to 23 ohm, 4:1 is a fair trade. With only the 10 ohm resistor, stay at 6:1.
