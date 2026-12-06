# Presentation figures

Slide-sized (16:9) figures that walk through how the design was chosen. The charts are generated from the same models as the design, so they follow `hackallax/data/baseline.toml`:

```bash
python -m hackallax.figures
```

That rebuilds everything in `presentation/figures/` in about two minutes (the gear ratio sweep is the slow one). `python -m hackallax.figures ratio` rebuilds one. Each chart's title states the conclusion, and its footnote lists the model and the assumptions behind it. All numbers are simulated; none are measured yet.

## Suggested order and talking points

### 1. The constraint: a tank, not a compressor

`figures/01_run_timeline.png`. The 120 psig regulator holds the nozzle at about 78 psig for the first 13 s. After that the 15 gal tank blows down and power falls with it. The score is the 30 s average (496 W) and the best 1 s (740 W), so the design has to spin up fast and make the most of the regulated window.

### 2. Where the power goes

`figures/02_power_flow.png`. Of about 2.3 kW of jet power at the best 1 s, about a third reaches the resistor. Half is lost in the buckets themselves (the air leaves with speed it didn't give up, plus friction and spill). Bucket windage is the next largest loss at about 9%, which is why the wheel has a shroud. Bearings, gear mesh and disc windage are about 1% each.

### 3. Nozzle throat

`figures/03_throat.png`. The hose and the 5 mm quick-connect drop pressure as flow rises, so a bigger throat gets more air at lower pressure and empties the tank sooner. The 30 s average peaks at 5.0 mm. The best 1 s keeps rising to about 5.3 mm, but the average is what most of the score depends on.

Supporting CAD: `../cad/nozzle_layout.png` (cross-section, 12 mm standoff, 2.1 mm clearance to the bucket tips).

### 4. Buckets

Supporting CAD: `../cad/pelton_bucket_drawing.png` (28 mm wide bucket sized for the 7 mm jet at the bucket).

### 5. Gear ratio

`figures/04_gear_ratio.png`. The Baldor 2 hp dyno motor on one 10 ohm resistor acts as a drag on the wheel that depends on the ratio. Below 6:1 it holds the wheel too slow. The curve is flat from about 6.4 to 7.2:1, and 15/98 (6.53:1) sits on that plateau at 496 W. The band between the two lines is the windage uncertainty, the largest unknown in the model; a spin-down test of the bare wheel would narrow it.

### 6. Gear pair

`figures/05_gear_pairs.png`. Laser-cut aluminum, module 2. The 15-tooth pinion is the weak gear, so it gets four plates against the gear's three, which takes its bending margin from about +67% (on three plates) to +116%. Mesh loss is about 3.5% for every pair; the friction coefficient behind that is a guess.

### 7. Bolt-on buckets: material

`figures/06_bucket_materials.png`. Printing the wheel in one piece takes too long, so buckets bolt to a laser-cut aluminum disc. PLA would hold at the design speed but come off at about 17,700 rpm, inside the possible runaway range (15,300 to 19,500 rpm if the load disconnects). PA6-CF holds to about 25,400 rpm.

### 8. Bolt-on buckets: attachment

`figures/07_bucket_layouts.png`. On a single plate, the bucket's centrifugal pull acts 3 mm off the joint and bends the tab, so the bolt pattern barely matters. Clamping the tab between two plates removes the offset and lifts the separation speed from 13,000 to 17,400 rpm (single plate) to 25,400 rpm.

Supporting CAD: `../cad/bolt_on_bucket.png`.

### 9. On the dyno

Supporting CAD: `../cad/engine_stack.png` and `../cad/frame_plates.png`. All dyno motors share one face (four M5 on a 130 mm circle) and spline, so one mount plate fits any of them. The gear on the motor axis sits inside the wheel's circle, so the wheel sits beyond it and the pinion reaches back on a tube.

These two drawings still show the printed spline hub. The team's 15/98 design keys the 98-tooth gear straight onto the spline instead (`../cad/gearbox/`), which shortens the stack. The frame drawings need regenerating for that before they go on a slide.

## Caveats to say out loud

- Every number comes from the simulation. The hose restriction, bucket windage, gear friction and material strengths are estimates. The measurements that would firm them up are listed at the end of the main README.
- The best 1 s and 30 s average assume a perfect 30 s run from a full 225 psig tank.
