# Presentation figures

Slide-sized (16:9) figures that walk through how the design was chosen. The charts are generated from the same models as the design, so they follow `hackallax/data/baseline.toml`:

```bash
python -m hackallax.figures
```

That rebuilds everything in `presentation/figures/` in about three minutes (the gear ratio sweep is the slow one). `python -m hackallax.figures ratio` rebuilds one. Each chart's title states the conclusion, and its footnote lists the model and the assumptions behind it. All numbers are simulated; none are measured yet.

## Suggested order and talking points

### 1. The constraint: a tank, not a compressor

`figures/01_run_timeline.png`. The 120 psig regulator holds the nozzle at about 78 psig for the first 13 s. After that the 15 gal tank blows down and power falls with it. With the final 19/98 gears and one 10 ohm resistor the run scores 447 W average and 683 W best 1 s (an 18 ohm load would give 496 / 742 W, figure 04b, but the organizer bank is 1 ohm or 10 ohm only, so 10 ohm is final). The score is the 30 s average and the best 1 s, so the design has to spin up fast and make the most of the regulated window.

### 2. Where the power goes

`figures/02_power_flow.png`. Of about 2.3 kW of jet power at the best 1 s, roughly 30% reaches the resistor (the figure computes the exact share for the current baseline). Half is lost in the buckets themselves (the air leaves with speed it didn't give up, plus friction and spill). Bucket windage is the next largest loss at about 9%, which is why the wheel has a shroud. Bearings, gear mesh and disc windage are about 1% each.

### 3. Nozzle throat

`figures/03_throat.png`. The hose and the 5 mm quick-connect drop pressure as flow rises, so a bigger throat gets more air at lower pressure and empties the tank sooner. The 30 s average peaks at 5.0 mm. The best 1 s keeps rising to about 5.3 mm, but the average is what most of the score depends on.

Supporting CAD: `../cad/nozzle/nozzle_layout.png` (cross-section, 12 mm standoff, 2.1 mm clearance to the bucket tips).

### 4. Buckets

Supporting CAD: `../cad/archive/one-piece-bucket/pelton_bucket_drawing.png` (28 mm wide bucket sized for the 7 mm jet at the bucket).

### 5. Gear ratio

`figures/04_gear_ratio.png`. The Baldor 2 hp dyno motor on one 10 ohm resistor acts as a drag on the wheel that depends on the ratio. On 10 ohm the curve is flat from about 6.4 to 7.2:1. The final pair, 19/98 (5.16:1), was set by fit: the pinion sits on an outer wheel flange and a 15-tooth pinion's root would not clear it. On 10 ohm that ratio gives about 447 W, roughly 50 W below the plateau. The band between the two lines is the windage uncertainty.

`figures/04b_load_resistance.png`. At 5.16:1 the generator needs a larger load to present the same drag (by about (6.53/5.16)², 1.6 times). 15 to 20 ohm would bring the run back to 491 to 496 W average, with current down to 6 to 7 A. The organizer bank is 1 ohm or 10 ohm only, so the team runs 10 ohm (final).

### 6. Gear pair

`figures/05_gear_pairs.png`. Laser-cut aluminum, module 2. The pinion is the weak gear, so it gets four plates against the gear's three. The final 19-tooth pinion has the highest margin of the pairs checked. Mesh loss is about 3.5% for every pair; the friction coefficient behind that is a guess.

### 7. Bolt-on buckets: material

`figures/06_bucket_materials.png`. Printing the wheel in one piece takes too long, so buckets bolt to a laser-cut aluminum disc. PLA would hold at the design speed but come off at about 17,700 rpm, inside the possible runaway range (15,300 to 19,500 rpm if the load disconnects). PA6-CF holds to about 25,400 rpm.

### 8. Bolt-on buckets: attachment

`figures/07_bucket_layouts.png`. On a single plate, the bucket's centrifugal pull acts 3 mm off the joint and bends the tab, so the bolt pattern barely matters. Clamping the tab between two plates removes the offset and lifts the separation speed from 13,000 to 17,400 rpm (single plate) to 25,400 rpm.

Supporting CAD: `../cad/archive/bolt-on-bucket-m4/bolt_on_bucket.png`.

### 9. On the dyno

Supporting CAD: `../cad/archive/frame/engine_stack.png` and `../cad/archive/frame/frame_plates.png`. All dyno motors share one face (four M5 on a 130 mm circle) and spline, so one mount plate fits any of them. The gear on the motor axis sits inside the wheel's circle, so the wheel sits beyond it and the pinion reaches back on a tube.

These two drawings still show the printed spline hub. The team's 19/98 design keys the 98-tooth gear straight onto the spline instead (`../cad/final/gears/`), which shortens the stack. The frame drawings need regenerating for that before they go on a slide.

## Caveats to say out loud

- Every number comes from the simulation. The hose restriction, bucket windage, gear friction and material strengths are estimates. The measurements that would firm them up are listed at the end of the main README.
- The best 1 s and 30 s average assume a perfect 30 s run from a full 225 psig tank.
