# Hackallax-Fighting-Mongooses

Sizing and simulation tools for a compressed-air Pelton wheel driving a brushed DC generator through laser-cut aluminum spur gears. A 15 gal tank at 225 psig blows down through a 120 psig regulator, a 1/4 in hose and a quick-connect into a nozzle; the score is electrical power into the load, 30 s average and best 1 s.

All code is in the `hackallax` package (numpy, scipy, matplotlib). Units are SI inside; `hackallax.gas` converts psig, gallons, rpm and SCFM.

## Setup

```
pip install -e ".[dev]"
```

```
python -m pytest
```

## Running

```
python -m hackallax.simulate
```

```
python -m hackallax.sweep
```

Every module also has a demo, for example `python -m hackallax.losses`, `python -m hackallax.gears` or `python -m hackallax.generator`.

The design lives in `hackallax/data/baseline.toml`. Edit it (or a copy passed to `load_config(path)`) and rerun. The final CAD is `cad/final/` (mainAssmFINAL).

## Current design

| Item | Value |
| --- | --- |
| Supply | 15 gal at 225 psig, no compressor; 120 psig regulator at the tank, then 1/4 in hose and 5 mm quick-connect (Cd 0.7 assumed until measured). About 53 SCFM at the start; the quick-connect (about 13.7 mm² effective) is the choke, not the nozzle throat |
| Nozzle | 5.0 mm throat, 5.83 mm exit (area ratio 1.36, Mach about 1.72, sized for about 60 psig run-mean), 8 deg diverging, female 1/4 NPT inlet, 12 mm standoff. About 79 psig at the nozzle at the start |
| Wheel | Pelton, PA6-CF printed on the H2S (SLS PA12 as backup), 200 mm pitch diameter, 24 buckets 28 x 17.5 x 7 mm, 165 deg, 217.5 mm over the tips |
| Housing | Aluminum containment band, PA6-CF shroud 1 to 2 mm off the bucket tips, open sides for the exhaust |
| Bearings | Two 608s (seals pulled, oiled) on a stationary 8 mm rod; the pinion bolts to the wheel hub |
| Drive | Laser-cut 1/8 in aluminum spur gears, module 2, 20 deg, 4+3 plates (pinion+gear). 19/98 teeth (5.16:1, wheel rpm / generator rpm), +0.25/-0.12 profile shift, 117.26 mm centers (set about 117.4 mm for backlash). The 19T pinion (43.0 mm tip, 34.0 mm root, 16 mm bore, 3 x M3 on a 24 mm circle) bolts to a second wheel flange outside the housing wall; the 200 mm 98T gear keys straight onto the dyno spline (`cad/final/gears/`). See `docs/gears.md` |
| Generator | Baldor 2 hp dyno motor (CDP3590) into one 10 ohm resistor, chosen in `docs/electronics.md` |
| Simulated run | 447 W average, 683 W best 1 s with 19/98 gears, wheel peak 6,256 rpm, generator about 1,213 rpm, 83 V, 8.3 A (nominal windage). 490 / 758 W with low windage. Earlier: 496 / 740 W with 15/98 at 8,250 rpm; 487 / 733 W with 16/97 and the one-piece wheel |
| Belt for comparison | The old 5:1 belt with a 20 ohm load gave 495 / 740 W; the same ratio on gears gives 492 / 735 W |

## Design log

This section records why the design is what it is, in the order the decisions were made. Each entry names the tool that backs it so the numbers can be rerun.

### Air supply

The original notes modelled the hose and quick-connects as a 4 mm orifice with Cd 0.8. Measuring the fitting showed the narrowest point is the 5 mm bore of the quick-connect, and the 1/4 NPT end opens to 8 mm. The baseline now uses 5 mm with Cd 0.7, the 0.7 being a guess that covers the poppet valve and hose friction. The blowdown model (`supply`) matches the notes' pressures and flows to within a few percent when given the notes' assumptions, which is how it was checked. A pressure-decay test through the real hose, fed to `supply.fit_restriction`, replaces the Cd guess.

The tank air cools from 293 K to about 240 K over the run (polytropic n = 1.25), which lowers late-run jet speed a little. A plastic line between the quick-connect and the nozzle would become the new choke, so the nozzle threads directly onto the plug.

### Regulator

The supply has a 120 psig regulator at the tank, upstream of the hose, and no compressor. The regulator holds 120 psig only while the tank stays roughly 10 psi above it (the 10 psi is an assumption). After that the regulator is wide open and the pressure falls with the tank. The hose and quick-connect after the regulator take a drop that grows with flow, so the nozzle never sees the full 120 psig. With a 5.0 mm throat the nozzle gets about 79 psig at the start. The regulator holds for about 13 s, and the nozzle inlet falls to about 24 psig by 30 s. Holding 120 psig for the whole run would take a throat of about 2.75 mm and give only about 150 W, so letting the regulator drop out is the better trade. The regulator caps the high-pressure start that used to give the best 1 s: on the 4:1 belt with no shroud the peak fell from about 1,030 W to about 590 W (the current 5:1 shroud case gives 740 W). `supply.regulator_outlet` models an ideal regulator with no droop; a real one sags a few psi at high flow, so read a gauge at full flow (about 53 SCFM) if it matters.

### Throat

Before the regulator, with the 5 mm quick-connect, the best throat moved from the notes' 3.5 mm to 4.0 mm. With the regulator, the nozzle sees about 79 psig at the start, and a bigger throat trades pressure for flow. Jet power peaks around 5.0 mm, and full runs agree (`docs/nozzle.md` has the table). 5.0 mm stays within about 3% of the best throat for hose Cd from 0.6 to 0.8. At 79 psig the jet still spreads to about 7 mm at the bucket, so the bucket design did not change.

### Losses and wheel speed

Adding windage, jet, bearing and belt losses (`losses`) and spin-up (`simulate`) took the notes' 585 W average down to about 380 W on the old design. Bucket windage is the biggest and least certain loss: depending on its drag coefficient the run average spans roughly 265 to 470 W. Windage grows with the cube of rim speed, so with losses the best operating point is a lower U/c than the textbook 0.5. A spin-down test of the bare wheel is the most useful early measurement.

### Buckets

Bucket size follows the jet. The 4.0 mm throat of the unregulated design gave a 6.1 mm expanded jet, about 7 mm at the bucket, so the design jet is 7 mm. The 5.0 mm throat at regulated pressure gives the same jet size. The textbook ranges are width 4 to 5 jet diameters, length 2 to 3, depth 0.8 to 1.2, and the Tygun rule gives about 30 buckets. Because windage dominates, narrower and fewer buckets won in full simulated runs: 4.0 d wide and 24 buckets gave 456 W average against 405 W for 4.5 d and 30 buckets (unregulated supply). 24 is the lowest count that still intercepts the whole jet up to U/c = 0.5 (`geometry.pelton_jet_capture`). Fewer looked better again in the model, but the windage model scales simply with bucket count and probably flatters very low counts, so 24 is the cautious pick. The cup is two ellipsoids sized so the lip leaves at 15 deg (a 165 deg bucket) with a 30 deg splitter (`cadgen.pelton_bucket`).

### Nozzle and standoff

The nozzle exit is sized for the run-mean inlet pressure (about 60 psig), which gives 5.83 mm. It runs under-expanded at the start and over-expanded at the end without separating. The bucket tips cross the jet line 42.7 mm before the tangent point, and the tip circle curves away below the jet line upstream of that, so the nozzle tip has to be slim: 7.8 mm OD tapering at 15 deg to a 22 mm body around the 1/4 NPT port. With 1.5 mm clearance the minimum standoff is 10.9 mm. 12 mm is used, with 2.1 mm of clearance at the exit lip. Standoff barely matters for power (about 0.5 W per mm) because most of the free jet length is fixed by the wheel geometry. Axial alignment on the splitter matters more. The quick-connect plug threads straight into the nozzle with no plastic line. Details are in `docs/nozzle.md`; the layout drawing is `cad/nozzle/nozzle_layout.png`.

### Wheel speed with the regulated supply

The question was whether the 200 mm wheel could run at about 10,000 rpm and be more efficient. The ideal bucket efficiency rises toward U/c = 0.5 (about 20,000 rpm here), but windage rises with the cube of speed, so the speed with the most net shaft power depends on how much windage there is. At the start of the run that speed is:

- about 5,000 rpm with high windage
- about 7,000 rpm with nominal windage
- about 9,000 rpm with low windage or with a shroud

In full runs, a 5:1 belt (or a higher load resistance) with the shroud gives about 495 W average and 740 W best 1 s at about 8,700 rpm. The 4:1 belt with no shroud gives 394 W and 593 W at about 6,200 rpm. Pushing on to 10,000 rpm with a 6:1 belt gives 477 W with the shroud and drops to 358 W without one. So the speed is only worth raising together with the shroud, and only to about 9,000 rpm. A spin-down test that measures the real windage settles the target speed. All of these runs use the belt loss and the placeholder generator.

### Housing, drive ratio and wheel material

The wheel runs in a housing with a stationary shroud around the bucket path, which roughly halves bucket windage in the loss model. With less drag the wheel can run faster, so the drive went from 4:1 to 5:1 (495 W average against 394 W without the shroud at 4:1). The shroud is PA6-CF, not PLA, because it sits 1 to 2 mm from the bucket tips and gets warm and loaded by the exhaust.

At about 8,700 rpm SLS PA12 is marginal on the rim ring: about +9% at 8,300 rpm becomes about -1% at 8,700 rpm (safety factor 3, moisture-conditioned). PA6-CF has +15% margin conditioned and +76% dry, so the wheel is PA6-CF printed flat on the H2S, with SLS PA12 as the backup. The printing approach for the cups is in `docs/materials-plan.md`.

Less drag also means a faster runaway: about 15,300 rpm unloaded with nominal windage and the shroud, close to the PA6-CF burst estimate of about 16,200 rpm. The containment band is aluminum, not part of the plastic housing.

### Gears and generator matching

No belt is available, so the drive is a pair of spur gears cut from the 1/8 in aluminum sheet (`gears`, `docs/gears.md`). The drive is a step-down: the pinion bolts to the wheel hub and ratio means wheel rpm / generator rpm, which is how the belt ratio was used (a higher ratio let the wheel spin faster).

Seen from the wheel, a brushed DC generator on a resistive load is viscous drag b = Ke² / (N² (Rw + RL)) (`generator`), so the ratio and the load resistance have to be chosen together. The challenge requires one of the four dyno motors, and `electronics` picked the Baldor 2 hp with a single 10 ohm resistor (current stays under its 10 A rating, the resistor under 1 kW). For that motor and load, 6:1 is the best ratio: 485 W average against 433 W at 5:1. The treadmill, scooter and hobby examples in `generator.py` are not allowed on the dyno and are kept only as model examples.

The gears are module 2, 20 deg, in stacked plates. Lewis bending uses the Barth "cast" velocity factor (conservative for laser-cut flanks) and the 6061-T6 fatigue strength, 96.5 MPa, with the alloy unconfirmed. 16/80 on 3+3 plates (96 mm centers, 164 mm gear OD) has +67% pinion margin and 3.4% mesh loss. 18/30 on 3+3 plates (48 mm centers) has +78%, or +18% on 2+2, and 3.8% mesh loss. The mesh loss assumes a friction coefficient of 0.17, which is a guess. Contact stress is 310 to 410 MPa, above aluminum's yield, so expect flank wear; grease the mesh and inspect it between runs. A PA6-CF printed gear is a fallback only.

Full simulated runs with the gear mesh loss in `simulate` (Baldor 2 hp, nominal windage, shroud on):

| Drive | Load | 30 s average | Best 1 s | Wheel / generator rpm | Peak current |
| --- | --- | --- | --- | --- | --- |
| Gears 16/96 (6:1) | 10 ohm | 485 W | 731 W | 7,530 / 1,255 | 8.6 A |
| Gears 16/96, low windage | 10 ohm | 556 W | 849 W | 8,114 / 1,352 | 9.2 A |
| Gears 16/80 (5:1) | 10 ohm | 433 W | 663 W | 5,975 / 1,195 | 8.1 A |
| Gears 16/80 (5:1) | 20 ohm | 492 W | 735 W | 8,691 / 1,738 | 6.1 A |
| Belt 5:1 (old model) | 20 ohm | 495 W | 739 W | 8,710 / 1,742 | 6.1 A |

The gear mesh loss (3.3 to 3.4%) is about what the belt model lost, so switching to gears costs roughly 1%. The friction coefficient behind the mesh loss is a guess.

Later revision: the pair became 16/97 on 4+3 plates. 97 is prime, so wear spreads over every tooth pair, and the fourth pinion plate lifts the pinion margin from +67% to +123%. The run is 487 / 733 W, within 2 W of 16/96. 16 teeth undercut slightly at 20 deg, so the pinion gets a +0.1 module profile shift and the gear -0.1. A handoff from a session without repo access suggested 5:1 (17/86), based on the placeholder generator and a 20 ohm load; with the Baldor and one 10 ohm resistor 17/86 gives 438 / 671 W, so 6:1 stays. The gears go in a bay outside the gear-side wall: the pinion bolts to the hub through a clearance hole, and an outer plate on spacers carries the rod support and the generator face, cut in one laser job so the 113 mm centers hold to about 0.1 mm. The generator sits downstream at about 3 o'clock, out of the exhaust, with its weight in a cradle. `docs/gears.md` has the stack-up and size checks.

### Generator gear hub

The dyno motor ends in the organizers' male spline, so the 97-tooth gear bolts to a printed hub that carries their female socket unchanged (`cadgen.spline_hub`, now `cad/archive/spline-hub/spline_hub.step`; superseded by the gear connectors in `cad/final/`). Torque runs spline, socket, six M4 bolts, gear plates. The generator torque is only about 6.4 N m at the best 1 s because of the 6:1 ratio, so the spline flanks see about 4 MPa even if only two teeth bear. The hub can also ride on two 608s on a stationary 8 mm rod to keep the backlash steady; the rod never carries torque, so there is no set screw or flat to slip. SLS PA12 is the preferred material. All four dyno motors share the 150 mm face with four M5 on a 130 mm circle, so one mount plate fits any of them. Details in `docs/archive/spline-hub.md`.

### Frame on the dyno

Superseded by the housing and gearbox plate in `cad/final/`; the plates below are in `cad/archive/frame/` and the note in `docs/archive/frame.md`.

The mount plate bolts to the dyno face (M5 holes slotted ±1 mm for backlash) and carries the wheel-rod hole 113 mm away. Laying out the stack showed that the gear hub on the spline reaches 32 mm inside the bucket tip circle, so the wheel cannot sit beside the gear as first drawn. The wheel now sits past the hub end, with its mid-plane about 75 mm from the dyno face, and the pinion reaches back to the gear plane on a PA6-CF tube from the wheel hub, with one 608 in the pinion and one in the wheel hub. Four 39.5 mm M5 standoffs join the mount plate to the housing gear-side wall, placed outside the gear's swept circle. 4:1 (16/65) was checked: with the one 10 ohm resistor it gives 344 / 536 W, about 30% down, because the generator brakes the wheel too hard; with about 23 ohm it gives 473 / 719 W. `cadgen.frame` makes the plates and `docs/archive/frame.md` has the stack-up and loads.

### 15/98 gears and presentation figures

The team's Fusion gearbox (`cad/final/gears/`) moved to 15/98, 6.53:1, at the same 113 mm centers, with the 98-tooth gear keyed directly onto the dyno spline and no printed hub. The baseline now uses it: 496 W average and 740 W best 1 s, about 9 W better than 16/97. A ratio sweep shows the 30 s average is flat from about 6.4 to 7.2:1 at nominal windage, so 6.53:1 sits on the plateau; the pinion bending margin on 4 plates is +116% and mesh loss about 3.5%. `python -m hackallax.figures` writes slide figures for the design story to `presentation/figures/`, with talking points in `presentation/README.md`. The frame drawings (`cadgen.frame`) still assume the printed hub and need updating for the keyed gear.

### 19/98 gears for the outer flange

The team mounts the pinion on a second wheel flange outside the housing wall, a copy of the `wheelFlange` part in the main CAD: a 32 mm disc 2.9 mm thick, a 15.8 mm boss and an 8 mm bore. The pinion slides over the boss and bolts to the disc. The 15T pinion's 25.5 mm root is smaller than that disc, so the 98T tips would hit it. The smallest module 2 pinion whose root clears it is 19T with a +0.25 shift (34.0 mm root, 43.0 mm tip). The team kept the 98T gear rather than grow it to 124T (251 mm, 143 mm centers, a new frame) and accepted the lower ratio.

The 98T gear keeps its -0.12 shift, so the shifts sum to +0.13 and the centers grow to 117.26 mm at a 20.34 deg working angle. Contact ratio 1.62, tip-to-root clearance 0.5 mm both ways, 1.5 mm from the 98T tips to the flange disc, and no undercut (19 teeth need -0.11 or more). A solid intersection of `cad/final/gears/pinion_19T.step` against `gear_98T.step` at mesh gives zero overlap, and a Fusion interference check of the pinion, gear, outer flange and housing in the main CAD found none.

`simulate` gives 447 W average and 683 W best 1 s, against 496 / 740 W for 15/98: about 10% less, because 5.16:1 is below the 6.4 to 7.2:1 plateau and the generator holds the wheel slower (6,256 rpm against 8,250). Current falls from 8.6 to 8.3 A and peak voltage from 86 to 83 V. The pinion bending margin rises from +117% to +132% and contact stress falls from 318 to 290 MPa (`gears.GearPair`, 822 W at 7,620 rpm). With the load open the wheel still reaches about 19,600 rpm at low windage, but it takes about 0.8 s to pass burst/1.5 against about 0.4 s, and the generator then turns about 3,800 rpm (2,500 rpm rated) with about 270 V open circuit. `gears.py` ignores profile shift, so it reports 117 mm centers and a 42 / 33 mm pinion; the STEP file has the shifted geometry. `cadgen.frame` now uses the 117.26 mm centers (it still draws the printed spline hub, not the keyed gear), and the slide figures use 19/98.

The lost 50 W comes from the load match, not the gears. At 5.16:1 the drag b = Ke² / (N² (Rw + RL)) needs RL + Rw about (6.53 / 5.16)², 1.6 times larger to hold the wheel at the same speed. A load sweep at 19/98 gives 491 / 740 W at 15 ohm, 496 / 742 W at 18 ohm (8,570 rpm wheel, 6.4 A) and 495 / 736 W at 20 ohm (`presentation/figures/04b_load_resistance.png`). The load is final at one 10 ohm resistor (decided 2026-12-06): the organizer bank offers only 1 ohm and 10 ohm, so 15 to 20 ohm is not available, and the 447 / 683 W figures stand.

### Bearings

The bronze bushings in the original notes would lose about 45 W at 10k rpm. 608 ball bearings lose about 25 W as delivered, nearly all of it seal drag, and about 5 W with the seals pulled and light oil (`bearings`). The gear tooth force is now the largest bearing load, about 53 to 60 N at peak power, in place of belt tension (110 to 230 N), so the 608s are less loaded than before. The wheel turns on the bearings around a stationary 8 mm linear rod held in rod holders, which avoids machining hardened rod.

### Structure and safety

Rim hoop stress depends only on rim speed. In normal running the wheel peaks around 6,000 to 9,000 rpm depending on drive ratio and load (`structures.check_rotor`). An unloaded runaway (a stripped gear or an open circuit) reaches 12,000 to 17,000 rpm across the windage range, and about 15,300 rpm with nominal windage and the shroud, near or above the burst estimate. So the wheel needs a containment band, and the generator must always have a fixed load connected while air is on.

### Bolt-on buckets

Printing the one-piece wheel takes too long, so the team asked whether individually printed buckets could be bolted to a laser-cut aluminum disc, and how. `bucket_mount` builds each bucket from the CAD cup plus a flat 6 mm tab (3.3 g in PA6-CF, 3.8 g in PLA) and checks six joints at 8,700 rpm and in runaway: two bolts radial, two tangential, two splayed back and three in a triangle on one plate, a dovetail in a slotted plate stack, and the tab clamped between two plates. On a single plate the centrifugal pull (about 240 N per bucket at 8,700 rpm) acts off the shear plane, so the tab bends and the bolts pry. The lapped layouts separate at 13,000 to 17,400 rpm in PA6-CF. Clamping the tab between two 1/8 in plates with two M4 bolts in line radially removes that, and the bucket then separates at about 25,400 rpm, limited by the cup-to-tab neck. The bolt pattern matters much less than the symmetry, because the jet force (13 to 17 N) is small next to the centrifugal pull.

PLA holds at 8,700 rpm with a thin margin (SF about 2.8 at the neck) but separates at about 17,700 rpm, below the low-windage runaway, and it relaxes any bolt clamp. So the buckets are PA6-CF, printed with the tab flat, with PLA only for fit checks. The aluminum plates are lightly loaded (SF 13 at 8,700 rpm in 6061-T6, 9 in 5052-H32). Plates, bolts and buckets roughly double the rotor inertia to 3.1 g m², which costs about 11 W of 30 s average in `simulate` (474 W against 485 W). A loose bucket carries 10 J at 8,700 rpm and about 50 J at 19,500 rpm, so the containment band needs to be about 3 mm of aluminum or more. Buckets need weighing and sorting to meet G6.3. Details, tables and assumptions are in `docs/bucket-mount.md`; the STEP, plate DXF and drawing come from `cadgen.bucket_mount`.

## Modules

| Module | Covers |
| --- | --- |
| `gas` | Air properties, unit conversions, choked and subsonic orifice flow, isentropic relations |
| `config` | Loads `baseline.toml` into dataclasses |
| `supply` | Tank blowdown through the hose and quick-connect, fitting the hose restriction from a measurement, throat sweep |
| `nozzle` | Jet speed and Mach, diverging section sizing, off-design behaviour, jet spreading |
| `wheel` | Pelton and Turgo torque, efficiency, runaway speed, Turgo velocity triangles |
| `geometry` | Bucket and blade sizing, bucket count check, nozzle placement and splitter tolerance, exhaust direction, CAD parameter export |
| `materials` | Material database (printed nylons, PLA, PETG, PC, SLS PA12, metals) and printer beds; design allowables |
| `structures` | Disc, rim and bucket stresses, inertia, balance grade, runaway and containment, bed fit, hub joint |
| `losses` | Disc and bucket windage, exhaust re-entrainment, jet losses, bucket finish, bearings, belt; loss budget |
| `bearings` | 608 ball bearing friction (SKF and Palmgren models), loads, speed limits, bushing comparison |
| `gears` | Spur gear pair geometry, Lewis bending, contact stress, mesh loss, bearing load |
| `generator` | Brushed DC machine model, drag seen at the wheel, ratio window for a motor, load functions for `simulate` |
| `electronics` | Dyno motor and load resistor selection, current, speed and resistor checks, R sweep, braking |
| `simulate` | Full run from rest: blowdown, wheel, losses, inertia, generator placeholder; 30 s average and best 1 s |
| `sweep` | Parameter sweeps over full runs |
| `bucket_mount` | Bolt-on buckets on an aluminum disc: bucket mass from CAD, joint checks per layout and material, separation speed, disc stress, projectile energy, balance |
| `nozzle_layout` | Nozzle internal profile, position against the bucket tip circle, minimum standoff, standoff sweep, body stress, STEP |

The generator in `simulate` is a placeholder (E = Ke rpm, I = E/(Rw+RL)). `generator.make_load_fns` builds `load_torque_fn` and `load_power_fn` for a measured motor; check them against the signature `simulate` expects before wiring them in.

## CAD

The final mechanical design is the team's SolidWorks assembly in `cad/final/` (mainAssmFINAL, Jack, 2026-12-05). Everything built and measured should match it. See `cad/README.md` for the full layout.

- `cad/final/`: `mainAssmFINAL.zip` as delivered, the parts unzipped in `solidworks/`, a full-assembly STEP (`mainAssmFINAL.step`), the laser-cut gear profiles in `gears/` and the housing gaskets in `gaskets/` (Jack's DXF in inches and 1:1 mm SVGs for the Cricut). `cad/final/README.md` lists the parts, the key dimensions and the clash and tolerance check.
- `cad/dyno/`: the organizers' dyno face and spline.
- `cad/nozzle/`: nozzle section and STEP from `python -m hackallax.cadgen.nozzle_drawing` (same 5.0 mm throat as `nozzle2` in the final assembly).
- `cad/archive/`: superseded designs, kept for reference. `cad/archive/README.md` says what replaced each.

The CAD scripts need CadQuery (`pip install -e ".[cad]"`). Scripts for superseded parts still run and write into `cad/archive/`:

```
python -m hackallax.cadgen.nozzle_drawing   # cad/nozzle/
python -m hackallax.cadgen.pelton_bucket    # cad/archive/one-piece-bucket/
python -m hackallax.cadgen.bucket_mount     # cad/archive/bolt-on-bucket-m4/
python -m hackallax.cadgen.spline_hub       # cad/archive/spline-hub/
python -m hackallax.cadgen.frame            # cad/archive/frame/
```

## Docs

- `docs/design-notes.md`: summary of the original design notes
- `docs/build-list.md`: parts plan with the materials on hand
- `docs/loss-minimization.md`: loss budget and what to change first
- `docs/bearing-608-2rs.md`: 608 bearing analysis and spin-down test
- `docs/nozzle.md`: nozzle profile, distance to the wheel, fitting connection
- `docs/materials-plan.md`: which material for which part, PA6-CF wheel with SLS PA12 as backup
- `docs/materials.md`: material comparison
- `docs/archive/`: superseded notes (printed spline hub, repo frame)
- `docs/gears.md`: gear pairs, stresses, mesh loss and matching to the generator
- `docs/electronics.md`: dyno motor and load resistor choice, R sweep, braking
- `docs/bucket-mount.md`: bolt-on buckets on an aluminum disc, layout and material choice
- `docs/schematic.pdf`: two-page schematic, tank to scored resistor and the 10 ohm load circuit (`python -m hackallax.schematic`)
- `docs/exploded_view_19-98.png` / `.pdf`: exploded view of the team CAD (mainAssmFINAL) with the critical dimensions and the run point
- `presentation/media/design_walkthrough_19-98.mp4`: 23 s render of mainAssmFINAL (orbit, 19/98 mesh close-up, run numbers); the motion is slowed down
- `presentation/media/demo_air_test.mp4`: 31 s phone video of the built engine on air in the test enclosure (H.264 copy of the team's Demo_Video.MOV, 1080 x 1920, 30 fps)

Material, bearing and motor values are marked `verified = false` where they could not be checked against a datasheet or a measurement. Check them before relying on them.

## Open items

Measurements that would replace guesses in the model:

- Hose pressure-decay test, fed to `supply.fit_restriction`, to replace the quick-connect Cd of 0.7.
- Regulator outlet gauge reading at full flow (about 53 SCFM), for droop and dropout.
- Bare-wheel spin-down, for windage. It sets the wheel speed and so the best ratio and load.
- Baldor 2 hp Ke and winding resistance, checked against the spec (open-circuit volts at a known rpm, and a 4-wire resistance reading).
- Aluminum plate alloy (6061-T6 is assumed for the gear allowable, 96.5 MPa).
- Pull test of a printed bolt-on bucket at the neck, to replace the guessed fillet Kt and strength factors in `bucket_mount`.
