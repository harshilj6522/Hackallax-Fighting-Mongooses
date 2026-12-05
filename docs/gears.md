# Gear drive

No belt is available, so the wheel drives the generator through spur gears laser cut from the 1/8 in (3.175 mm) aluminum sheet and stacked into plates. The numbers here come from `python -m hackallax.gears` and `python -m hackallax.generator`.

## Direction and ratio

The drive is a step-down. The pinion bolts to the wheel hub, the gear sits on the generator, and ratio = wheel rpm / generator rpm = gear teeth / pinion teeth. This matches how the old belt ratio was used, where a higher ratio let the wheel spin faster. It still needs confirming against `simulate.py`.

## Load case

All checks use 822 W of shaft power at 8,700 rpm on the wheel. That is the 740 W best 1 s from the 5:1 belt run divided by 0.9, the efficiency assumed for the old drive and generator together. The pinion torque is 0.90 N m.

## Pairs

Module 2, 20 deg pressure angle, full-depth teeth. The pinion root has to be at least about 24.4 mm to clear the hub bolts.

| Pair | Ratio | Plates | Centers | Pinion OD / root | Gear OD | Pitch speed | Lewis stress | Pinion margin | Contact stress | Mesh loss | Bearing load |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16/80 | 5:1 | 3+3 | 96 mm | 36 / 27 mm | 164 mm | 14.6 m/s | 58 MPa | +67% | 314 MPa | 3.4% | 60 N |
| 18/30 | 5:3 | 3+3 | 48 mm | 40 / 31 mm | 64 mm | 16.4 m/s | 54 MPa | +78% | 338 MPa | 3.8% | 53 N |
| 18/30 | 5:3 | 2+2 | 48 mm | 40 / 31 mm | 64 mm | 16.4 m/s | 81 MPa | +18% | 414 MPa | 3.8% | 53 N |

Contact ratio is 1.66 for 16/80 and 1.59 for 18/30.

## Assumptions

- Lewis bending with the Barth "cast" velocity factor Kv = (3.05 + V) / 3.05, which is 5.8 to 6.4 here. That is conservative for laser-cut flanks, but cut edges have a heat-affected skin and some taper.
- The allowable bending stress is 96.5 MPa, the 6061-T6 fatigue strength. The sheet alloy has not been confirmed. 5052-H32 would be weaker.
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
| 16/96 (6:1) | 10 ohm | 485 W | 731 W | 7,530 / 1,255 | 8.6 A |
| 16/96, low windage | 10 ohm | 556 W | 849 W | 8,114 / 1,352 | 9.2 A |
| 16/80 (5:1) | 10 ohm | 433 W | 663 W | 5,975 / 1,195 | 8.1 A |
| 16/80 (5:1) | 20 ohm | 492 W | 735 W | 8,691 / 1,738 | 6.1 A |
| 5:1 belt, old model | 20 ohm | 495 W | 739 W | 8,710 / 1,742 | 6.1 A |

16/96 has the same pinion as 16/80, so its bending margin is the same. The gear grows to 196 mm OD and the centers to 112 mm, which still fits the H2S bed and the laser cutter. The baseline uses 16/96 with one 10 ohm resistor, the electronics choice.

The challenge requires one of the four dyno motors, so the treadmill, scooter and hobby examples above are model examples only.

## Build notes

- Cut both gears in the same job, from the same sheet. Deburr the flanks with a file and keep the tooth profile.
- Pin or bolt the plates through at least three holes so the stack can't shear apart. Glue alone is not enough.
- Set the center distance with slotted holes on the generator mount, then shim for a little backlash (about 0.1 mm).
- Fix the load resistor to the generator terminals before any air run. If the gear strips or the circuit opens, the wheel runs away toward about 15,300 rpm.
- A PA6-CF printed gear is a fallback only. At 54 to 81 MPa bending it has no margin.
