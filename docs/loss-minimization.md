> The drive is now laser-cut spur gears, not a belt. In the simulator the gear mesh loss (about 3.3 % of transmitted power, `GearPair.mesh_loss_fraction`, friction 0.17 guessed) replaces the belt line below; it is about the same size. The tables here were made with the earlier belt and bushing assumptions.

# Loss minimization for the impulse wheel

This guide covers where the jet power goes between the nozzle and the generator shaft, which losses are worth fighting, and how to measure them. All numbers come from `hackallax/losses.py`; rerun `python3 -m hackallax.losses` after changing the design. Generator losses (winding, brushes, no-load torque) are owned by the electronics side and are not included.

## How the losses are split

The jet power is 0.5 mdot c^2. The ideal bucket formula splits it exactly into three parts: bucket work mdot U (c - U)(1 + k cos beta), bucket friction 0.5 mdot (1 - k^2)(c - U)^2, and the leaving loss 0.5 mdot c2^2, where c2 is the absolute velocity of the air leaving the bucket. `hackallax.wheel` already accounts for the last two through k and beta, so in the simulator they are not subtracted again.

Everything else is subtracted from the bucket work. The jet-approach losses (entrainment over the standoff, misalignment, jet slipping past buckets) and the shaft losses (disc windage, bucket windage, exhaust re-entrainment, bearings, belt, seal) are available as a torque from `total_loss_torque(omega, model, mdot, c, load_torque)` and as watts from `loss_breakdown(...)`.

## Baseline loss budget, 200 mm wheel

Operating points are the design-notes predicted run: 9,600 / 5,700 / 3,100 rpm, mdot 0.030 / 0.019 / 0.013 kg/s, c 466 / 412 / 358 m/s (c at 15 s and 30 s from 70 % of the ideal jet energy at the noted nozzle pressures, with tank cooling). Baseline assumptions: 30 buckets 27 x 16 mm, k = 0.5, housing with 10 mm side gaps and no shroud, 5 % exhaust re-entrainment, 0.3 mm jet offset from the splitter, 3 % of the jet missing the buckets, two 8 x 14 mm bronze bushings with ISO VG 22 oil at 30 C, 3 mm pitch timing belt on a 24 mm wheel pulley. Values are W with % of jet power in brackets.

| item | t = 0 s | t = 15 s | t = 30 s |
|---|---:|---:|---:|
| wheel rpm | 9600 | 5700 | 3100 |
| U (m/s), U/c | 101, 0.22 | 60, 0.14 | 32, 0.09 |
| relative Mach (c-U)/a | 1.34 | 1.31 | 1.22 |
| jet power | 3257 (100) | 1613 (100) | 833 (100) |
| bucket friction (k) | 1503 (46.1) | 884 (54.8) | 517 (62.0) |
| leaving loss | 120 (3.7) | 136 (8.4) | 113 (13.5) |
| jet entrainment | 21 (0.6) | 5.4 (0.3) | 1.3 (0.2) |
| jet misalignment | 8.2 (0.3) | 3.0 (0.2) | 1.0 (0.1) |
| jet miss/slip | 49 (1.5) | 18 (1.1) | 6.1 (0.7) |
| disc windage | 23 (0.7) | 5.4 (0.3) | 1.0 (0.1) |
| bucket windage | 753 (23.1) | 158 (9.8) | 25 (3.0) |
| exhaust re-entrainment | 29 (0.9) | 10 (0.6) | 3.5 (0.4) |
| bearings | 41 (1.3) | 15 (0.9) | 4.3 (0.5) |
| belt | 21 (0.7) | 11 (0.7) | 4.8 (0.6) |
| seal | 0 | 0 | 0 |
| net to generator shaft | 689 (21.1) | 367 (22.8) | 156 (18.8) |

Run-average net shaft power (Simpson over the three points) is about 386 W. The design notes, which ignored windage, bearings and belt, predicted 1.4 kW electrical at the start. The difference is mostly bucket windage.

Two things dominate. Bucket friction (k = 0.5) takes half the jet power, and bucket windage takes a quarter of it at the start. The bucket windage number is the least certain item in the table: with the low and high drag coefficients it ranges from 300 W to 1,900 W at the start (nominal 750 W). It needs to be measured early with a spin-down test.

With a 250 mm wheel at the same rim speed (belt ratio 3.2, 36 buckets) the net at the start drops to 536 W, because disc and bucket windage grow with wheel size at a given rim speed. The bearings lose less because the shaft turns slower. A bigger wheel only helps if it lets you run at a better U/c, and windage pushes the other way.

## Why the wheel runs slower than U/c = 0.5 would suggest

Without windage the bucket work peaks at U/c = 0.5, which is where the leaving loss is smallest. At the start that would need a rim speed of 230 m/s, which is beyond what a printed wheel survives (hoop stress rho U^2 is about 53 MPa at 230 m/s) and would make bucket windage, which grows with U^3, enormous. With all the losses included and the rim speed capped at 120 m/s, the best wheel speeds are:

| time | best rpm | U/c | net W | baseline net W |
|---|---:|---:|---:|---:|
| 0 s | 7,040 | 0.16 | 853 | 689 |
| 15 s | 5,400 | 0.14 | 369 | 367 |
| 30 s | 4,220 | 0.12 | 171 | 156 |

So at the start the wheel should be loaded harder (run slower) than the baseline, and at the end it should run a bit faster. The electronics person controls this through the load resistance and the belt ratio. Reducing bucket windage moves the optimum back up towards higher U/c, which is why the shroud is worth more than its direct saving.

## Recommendations ranked by watts saved

Each line is one change from the baseline, with the run-average gain in net shaft power and the gain at the start.

| change | run-average W | W at start |
|---|---:|---:|
| stationary shroud around the bucket path | 114 | 365 |
| 24 buckets instead of 30 (windage only, see trade-off) | 48 | 154 |
| run at the best speed for the load (U/c 0.12-0.16) | 31 | 164 |
| sand or smooth the bucket surfaces | 25 | 58 |
| VG 5 spindle oil instead of VG 22 | 13 | 32 |
| timing belt instead of classical V-belt | 12 | 22 |
| 608-2Z ball bearings instead of bushings | 12 | 30 |
| 6 mm shaft and 10 mm bushings | 10 | 24 |
| VG 10 oil instead of VG 22 | 10 | 23 |
| exhaust vents, re-entrainment 5 % to 1 % | 9 | 22 |
| nozzle standoff 12 to 6 mm and alignment to 0.1 mm | 7 | 17 |
| housing side gap 3 mm instead of 10 mm | 1 | 2 |

All of shroud, vents, smoothing, VG 5 oil and the nozzle changes together raise the run-average from 386 W to 555 W (689 to 1,187 W at the start), and to about 590 W when the load is also set for the best speed.

### Shroud the bucket path

The buckets act like a crude centrifugal fan: they drag air round, fling it outwards and draw fresh air in from the sides. A stationary sheet-metal or printed shroud that follows the bucket path with a few millimetres of clearance on the outside and the sides cuts that through-flow. Leave openings only where the jet enters and where the exhaust leaves. The model assumes it halves bucket windage (range 0.3 to 0.7 of the unshrouded value). Close the gap between the shroud and the bucket tips as far as runout and thermal growth allow, 2 to 3 mm is a reasonable start. This is the largest single gain.

### Bucket count

Each bucket adds its own windage, so fewer buckets lose less. Going from 30 to 24 saves 154 W at the start in the model. It pays only if the extra jet that slips between buckets or hits bucket backs stays below about 9 % of the bucket work at the start, 5 % at 15 s and 2.5 % at 30 s. Use `hackallax.geometry` to get the miss fraction for each count, then feed it into `LossGeometry.jet_miss_fraction` and compare net power. Do not go below the count at which the jet is never fully intercepted.

### Set the load for the best speed

See the section above. This costs nothing in hardware; it is a choice of load resistance and belt ratio, which the electronics person owns. Use `best_speed(mdot, c, model)` to get the target wheel speed at each point in the run.

### Bucket finish

The air leaves the bucket at about half its entry relative speed. In water the same bucket would keep 0.9 or more. Three things cause the difference. An air sheet in air has no free surface, so it mixes with the surrounding air and loses momentum. The relative flow is supersonic. And the jet spreads into a sheet under 1 mm thick, so 0.1-0.2 mm FDM layer lines are a large roughness relative to the sheet. The parametric k model in `bucket_k` gives:

| finish | ks (mm) | k |
|---|---:|---:|
| FDM, 0.2 mm layers | 0.15 | 0.54 |
| FDM, 0.1 mm layers | 0.08 | 0.56 |
| SLS PA12 as printed | 0.04 | 0.58 |
| sanded or vapour smoothed | 0.010 | 0.60 |
| coated and polished | 0.002 | 0.61 |

Sanding the inside of the buckets until the layer lines are gone, or filling them with a thin epoxy coat, is worth about 60 W at the start. Print the buckets so the layer lines run along the flow (across the splitter) if the wheel orientation allows. The splitter edge should be sharp and symmetric.

### Bearings

Petroff friction of an oiled bushing is T = 2 pi mu R^3 L omega / c_radial, so the loss grows with the oil viscosity, the cube of the shaft radius and the square of the speed. At 9,600 rpm two 8 x 14 mm bushings with 0.016 mm diametral clearance lose about 67 W with VG 22 at 20 C, 27 W at 40 C, 12 W with VG 10 at 40 C and 6 W with VG 5 at 40 C. The Sommerfeld number is 0.5 to 8, so the bushings are lightly loaded and Petroff holds; the Raimondi-Boyd correction only matters for lower speeds or higher belt tension. Use the thinnest oil that keeps a film (VG 5 to VG 10 spindle oil), keep the shaft at 8 mm or smaller, and do not over-tension the belt. A pair of shielded 608 ball bearings costs about 10 W at 9,600 rpm and removes the dependence on oil temperature; avoid contact-sealed (2RS) bearings, which add seal drag.

The bushings will warm up during the run, which thins the oil and lowers the loss, so the cold-start numbers are a worst case.

### Exhaust venting

The air leaves each side of the bucket at about 90 m/s at the start, mostly backwards and sideways. If it hits the housing wall and bounces back into the bucket path it acts as a brake. Put openings in the housing side walls opposite the bucket exits, sized so the exhaust leaves slowly: `exhaust_vent_area(mdot)` gives about 35 cm^2 total at the start flow for an exit speed of 15 m/s, allowing 2.5 times the jet mass flow for air the wheel pumps and the jet entrains. Angle the walls to guide the exhaust out rather than back towards the wheel, and keep the jet entry region clear of returning flow. The model uses 5 % re-entrainment for a tight housing and 1 % for a well-vented one; both are estimates.

### Belt

A 4:1 ratio with the wheel turning faster means the small pulley is on the wheel. A 24 mm pitch diameter wheel pulley gives 12 m/s belt speed at 9,600 rpm, and a 35 mm one gives 18 m/s, both well under the typical limits (timing belts roughly 40 m/s, poly-V roughly 50 m/s, classical V-belts roughly 30 m/s; check the maker's tables for the chosen section). A large pulley on the wheel would be wrong for this ratio and also too fast: 100 mm at 9,600 rpm is 50 m/s. Use a 3 mm pitch GT or HTD timing belt, 9 mm or wider, on a 24 to 30 tooth wheel pulley (pitch diameter 23 to 29 mm) and a 96 to 120 tooth generator pulley, or a 5 mm pitch HTD belt if the 3 mm one is short of torque capacity. Timing belts are about 97 % efficient at rated load and do not slip; a classical V-belt is closer to 94 % and needs a 50 mm or larger pulley. Belt windage is under 1 W.

### Nozzle standoff and alignment

At 12 mm (2 jet diameters) the jet is still inside its potential core, so the centreline speed has not dropped; the loss is the surrounding air the jet drags along, about 20 W at the start. Halving the standoff to 6 mm and aligning the jet to within 0.1 mm of the splitter saves about 17 W at the start. The misalignment model charges about 2 % of the bucket work for an offset of 0.1 jet diameters and 12 % for 0.25 diameters, so a rigid, adjustable nozzle mount is worth having. Keep the jet tangent to the pitch circle; a 3 degree aiming error costs under 1 %.

### Housing gap

A close housing lowers disc friction compared with a free disc: 42 W free, 23 W with 10 mm side gaps, 21 W with 3 mm gaps at the start (Daily and Nece regime IV, turbulent with separate boundary layers, moving to regime III, merged boundary layers, below about 5 mm). The disc is a small loss either way. The housing matters much more for what it does to the buckets and the exhaust (shroud and vents above), and as containment: a wheel that loses its load runs away towards a large fraction of c and will burst.

### Balance and seals

Imbalance does not appear in the budget directly, but it raises the bearing load and wears the bushings, which raises friction. Balance the wheel after the buckets are fitted. The shaft passes through the housing in a plain clearance hole, which has no friction; a lip seal would cost 20 to 50 W at the start and is not needed for an air machine.

## Relative Mach number and shocks

The jet static temperature is T0 - c^2 / (2 cp), about 185 K at the start (108 K below the stagnation temperature), so the speed of sound in the jet is only about 270 m/s. The flow relative to the bucket, (c - U)/a, is 1.34 at the start, 1.31 at 15 s and 1.22 at 30 s: supersonic for the whole run. Expect a detached shock ahead of the splitter and shock-turning in the bucket. A normal shock at M = 1.34 would cost only about 1 % of the relative speed, so the shock itself is not the main cause of the low k; mixing of the air sheet with the surrounding air and wall friction on a thin, rough sheet are. Water Pelton experience (k 0.9 or more) does not transfer.

## Tests to measure the losses

Spin-down test. Spin the wheel up with the jet, shut the air off and log speed against time with an optical tachometer or a magnet and Hall sensor at 1 kHz. The loss torque is T = -I domega/dt. Get the inertia I from the CAD mass properties or a pendulum test. With the belt off, fit T(omega) = a + b omega + c omega^2: b is mostly the bushings (Petroff), c omega^2 is mostly bucket windage. The model predicts about 0.81 N m at 9,600 rpm and 0.21 N m at 4,800 rpm, which means a printed wheel of roughly 0.005 kg m^2 slows by about 160 rad/s^2 at the start, so the test needs a few seconds.

Housing on and off. Repeat the spin-down with the housing removed, with the housing fitted, and with the shroud fitted. The difference isolates the housing effect on disc and bucket windage.

Bucket windage alone. Run the spin-down with a plain disc of the same mass and size (no buckets) and compare. The difference is bucket windage, which tells you whether the low, nominal or high Cd applies, and decides the bucket count and shroud questions.

Bearing loss. Spin the bare shaft in its bushings with a known flywheel, at two oil temperatures and with two oil grades. Or measure the motoring current of a small DC motor driving the shaft.

Belt loss. Spin-down with and without the belt (generator open circuit), then the difference at matching speed is belt plus generator no-load torque. The electronics person can supply the generator no-load figure to separate the two.

Jet alignment. Paint the buckets with a thin layer of marker or chalk and run a short burst. The wear pattern shows where the jet lands relative to the splitter. A static force test (wheel locked, load cell on the rim) at several nozzle offsets gives the stall torque, which should be highest when the jet is centred.

Exhaust re-entrainment. Run at a fixed load with the vents taped shut and open, and compare speed. Tufts of yarn near the bucket path show where the flow returns.

Bucket k. The stall torque with the wheel locked is mdot c (1 + k cos beta) r, so with mdot from the tank pressure decay and c from the nozzle model, a load cell gives k directly. Compare a raw FDM wheel with a sanded one.

## Assumptions to check first

The bucket windage drag coefficient (nominal 0.10 per bucket at pitch speed, range 0.04 to 0.25) and the shroud factor (0.5) are engineering estimates scaled from hydro Pelton ventilation losses; the spin-down test should replace them. The k model is calibrated so a 0.2 mm-layer FDM bucket lands near the design-notes value of 0.5, so the finish comparison is more reliable than the absolute k. Re-entrainment fraction, jet entrainment coefficient and the misalignment loss law are rough. The Daily and Nece correlations assume a sealed casing with no through-flow; the real housing has the jet blowing through it, which raises disc friction somewhat. The disc friction convention used is the total moment on both faces, M = 0.5 Cm rho omega^2 r^5, which is the convention Daily and Nece's constants and the free-disc constants 3.87 and 0.146 belong to.

## References

Daily, J.W. and Nece, R.E. (1960). Chamber dimension effects on induced flow and frictional resistance of enclosed rotating disks. ASME Journal of Basic Engineering 82, 217-232.

Schlichting, H. Boundary-Layer Theory (free rotating disc: Cochran laminar and von Karman turbulent moment coefficients).

Raimondi, A.A. and Boyd, J. (1958). A solution for the finite journal bearing and its application to analysis and design. ASLE Transactions 1. Tabulated in Shigley's Mechanical Engineering Design.

Palmgren, A. Ball and Roller Bearing Engineering (friction torque M = M0 + M1, as in older SKF catalogues).

Ricou, F.P. and Spalding, D.B. (1961). Measurements of entrainment by axisymmetrical turbulent jets. Journal of Fluid Mechanics 11.
