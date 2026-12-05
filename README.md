# Hackallax-Fighting-Mongooses

Sizing and simulation tools for a compressed-air impulse wheel (Pelton or Turgo) driving a generator through a belt. A 15 gal tank at 225 psig blows down through a 1/4 in hose and quick-connect into a nozzle; the score is electrical power into the load, 30 s average and best 1 s.

All code is in the `hackallax` package (numpy, scipy, matplotlib). Units are SI inside; `hackallax.gas` converts psig, gallons, rpm and SCFM.

## Setup

```bash
pip install -e ".[dev]"
```

```bash
python -m pytest
```

## Running

```bash
python -m hackallax.simulate
```

```bash
python -m hackallax.sweep
```

Every module also has a demo, for example `python -m hackallax.losses` or `python -m hackallax.bearings`.

The design lives in `hackallax/data/baseline.toml`. Edit it (or a copy passed to `load_config(path)`) and rerun.

## Current design

| Item | Value |
|---|---|
| Supply | 15 gal at 225 psig, no compressor; 120 psig regulator at the tank, then hose and 5 mm quick-connect (Cd 0.7 assumed until measured) |
| Nozzle | 5.0 mm throat, 5.83 mm exit, 8 deg diverging, female 1/4 NPT inlet, 12 mm standoff |
| Wheel | Pelton, PA6-CF printed on the H2S (SLS PA12 as backup), 200 mm pitch diameter, 24 buckets 28 x 17.5 x 7 mm, 165 deg, 217.5 mm over the tips |
| Housing | Aluminum containment band, PA6-CF shroud 1 to 2 mm off the bucket tips, open sides for the exhaust |
| Drive | 5:1 GT3 belt (24 / 120 tooth), wheel on two 608 bearings (seals pulled, oiled) on a stationary 8 mm rod |
| Simulated run | about 495 W average, 740 W best 1 s, peak 8,700 rpm (nominal windage with the shroud, 20 ohm placeholder load) |

## Design log

This section records why the design is what it is, in the order the decisions were made. Each entry names the tool that backs it so the numbers can be rerun.

### Air supply

The original notes modelled the hose and quick-connects as a 4 mm orifice with Cd 0.8. Measuring the fitting showed the narrowest point is the 5 mm bore of the quick-connect, and the 1/4 NPT end opens to 8 mm. The baseline now uses 5 mm with Cd 0.7, the 0.7 being a guess that covers the poppet valve and hose friction. The blowdown model (`supply`) matches the notes' pressures and flows to within a few percent when given the notes' assumptions, which is how it was checked. A pressure-decay test through the real hose, fed to `supply.fit_restriction`, replaces the Cd guess.

The tank air cools from 293 K to about 240 K over the run (polytropic n = 1.25), which lowers late-run jet speed a little. A plastic line between the quick-connect and the nozzle would become the new choke, so the nozzle threads directly onto the plug.

### Regulator

The supply has a 120 psig regulator at the tank, upstream of the hose, and no compressor. The regulator holds 120 psig only while the tank stays roughly 10 psi above it (the 10 psi is an assumption). After that the regulator is wide open and the pressure falls with the tank. The hose and quick-connect after the regulator take a drop that grows with flow, so the nozzle never sees the full 120 psig. With a 5.0 mm throat the nozzle gets about 79 psig at the start. The regulator holds for about 13 s, and the nozzle inlet falls to about 24 psig by 30 s. Holding 120 psig for the whole run would take a throat of about 2.75 mm and give only about 150 W, so letting the regulator drop out is the better trade. The regulator caps the high-pressure start that used to give the best 1 s: the peak fell from about 1,030 W to about 590 W. `supply.regulator_outlet` models an ideal regulator with no droop; a real one sags a few psi at high flow, so read a gauge at full flow if it matters.

### Throat

Before the regulator, with the 5 mm quick-connect, the best throat moved from the notes' 3.5 mm to 4.0 mm. With the regulator, the nozzle only sees about 79 to 100 psig, and a bigger throat trades pressure for flow. Jet power peaks around 5.0 mm, and full runs agree (`docs/nozzle.md` has the table). 5.0 mm stays within about 3% of the best throat for hose Cd from 0.6 to 0.8. At 79 psig the jet still spreads to about 7 mm at the bucket, so the bucket design did not change.

### Losses and wheel speed

Adding windage, jet, bearing and belt losses (`losses`) and spin-up (`simulate`) took the notes' 585 W average down to about 380 W on the old design. Bucket windage is the biggest and least certain loss: depending on its drag coefficient the run average spans roughly 265 to 470 W. Windage grows with the cube of rim speed, so with losses the best operating point is a lower U/c than the textbook 0.5. A spin-down test of the bare wheel is the most useful early measurement.

### Buckets

Bucket size follows the jet. The 4.0 mm throat of the unregulated design gave a 6.1 mm expanded jet, about 7 mm at the bucket, so the design jet is 7 mm. The 5.0 mm throat at regulated pressure gives the same jet size. The textbook ranges are width 4 to 5 jet diameters, length 2 to 3, depth 0.8 to 1.2, and the Tygun rule gives about 30 buckets. Because windage dominates, narrower and fewer buckets won in full simulated runs: 4.0 d wide and 24 buckets gave 456 W average against 405 W for 4.5 d and 30 buckets (unregulated supply). 24 is the lowest count that still intercepts the whole jet up to U/c = 0.5 (`geometry.pelton_jet_capture`). Fewer looked better again in the model, but the windage model scales simply with bucket count and probably flatters very low counts, so 24 is the cautious pick. The cup is two ellipsoids sized so the lip leaves at 15 deg (a 165 deg bucket) with a 30 deg splitter (`cad.pelton_bucket`).

### Nozzle and standoff

The nozzle exit is sized for the run-mean inlet pressure (about 60 psig), which gives 5.83 mm. It runs under-expanded at the start and over-expanded at the end without separating. The bucket tips cross the jet line 42.7 mm before the tangent point, and the tip circle curves away below the jet line upstream of that, so the nozzle tip has to be slim: 7.8 mm OD tapering at 15 deg to a 22 mm body around the 1/4 NPT port. With 1.5 mm clearance the minimum standoff is 10.9 mm. 12 mm is used, with 2.1 mm of clearance at the exit lip. Standoff barely matters for power (about 0.5 W per mm) because most of the free jet length is fixed by the wheel geometry. Axial alignment on the splitter matters more. The quick-connect plug threads straight into the nozzle with no plastic line. Details are in `docs/nozzle.md`; the layout drawing is `cad/nozzle_layout.png`.

### Wheel speed with the regulated supply

The question was whether the 200 mm wheel could run at about 10,000 rpm and be more efficient. The ideal bucket efficiency rises toward U/c = 0.5 (about 20,000 rpm here), but windage rises with the cube of speed, so the speed with the most net shaft power depends on how much windage there is. At the start of the run that speed is:

- about 5,000 rpm with high windage
- about 7,000 rpm with nominal windage
- about 9,000 rpm with low windage or with a shroud

In full runs, a 5:1 belt (or a higher load resistance) with the PLA shroud gives about 495 W average and 740 W best 1 s at about 8,700 rpm. The baseline 4:1 belt with no shroud gives 394 W and 593 W at about 6,200 rpm. Pushing on to 10,000 rpm with a 6:1 belt gives 477 W with the shroud and drops to 358 W without one. So the speed is only worth raising together with the shroud, and only to about 9,000 rpm. A spin-down test that measures the real windage settles which belt ratio to use.

### Housing, belt ratio and wheel material

The wheel runs in a housing with a stationary shroud around the bucket path, which roughly halves bucket windage in the loss model. With less drag the wheel can run faster, so the belt went from 4:1 to 5:1 (495 W average against 394 W without the shroud at 4:1).

At about 8,700 rpm SLS PA12 is marginal on the rim ring (a warn at safety factor 3 when moisture-conditioned). PA6-CF has +15 % margin conditioned and +76 % dry, so the wheel is PA6-CF printed flat on the H2S, with SLS PA12 as the backup. The printing approach for the cups is in `docs/materials-plan.md`.

Less drag also means a faster runaway: about 15,300 rpm unloaded with nominal windage and the shroud, at the PA6-CF burst estimate of about 16,200 rpm. The containment band is aluminum, not part of the plastic housing.

### Bearings

The bronze bushings in the original notes would lose about 45 W at 10k rpm. 608 ball bearings lose about 25 W as delivered, nearly all of it seal drag, and about 5 W with the seals pulled and light oil (`bearings`). Belt tension is the largest bearing load. The wheel turns on the bearings around a stationary 8 mm linear rod held in rod holders, which avoids machining hardened rod.

### Structure and safety

Rim hoop stress depends only on rim speed. In normal running the wheel peaks around 6,000 to 9,000 rpm depending on belt ratio (the SLS PA12 rim ring has 9% margin at 8,300 rpm, safety factor 3, conditioned; `structures.check_rotor`). An unloaded runaway (belt break or open circuit) can reach 12,000 to 17,000 rpm depending on windage, near or above the burst estimate, so the wheel needs a containment band and the generator must never be left open circuit with air on.

## Modules

| Module | Covers |
|---|---|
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
| `simulate` | Full run from rest: blowdown, wheel, losses, inertia, generator placeholder; 30 s average and best 1 s |
| `sweep` | Parameter sweeps over full runs |
| `nozzle_layout` | Nozzle internal profile, position against the bucket tip circle, minimum standoff, standoff sweep, body stress, STEP |

The generator in `simulate` is a placeholder (E = Ke rpm, I = E/(Rw+RL)). The electronics side can replace it with `load_torque_fn` and `load_power_fn`.

## CAD

`hackallax/cad/pelton_bucket.py` builds the recommended Pelton bucket from `BucketParams` and writes STEP files and a dimensioned drawing. It needs CadQuery (`pip install -e ".[cad]"`).

```bash
python -m hackallax.cad.pelton_bucket
```

Outputs in `cad/`:

- `pelton_bucket.step`: one bucket with its root block, at wheel angle 0
- `pelton_bucket_pair.step`: two adjacent buckets on a rim-ring segment
- `pelton_bucket_drawing.png`: front view, sections, side view, isometric and title block
- `nozzle.step`: nozzle body (threads not modelled; the port is the 7/16 in tap-drill bore)
- `nozzle_layout.png`: nozzle and fitting on the wheel, nozzle section with every dimension, wheel section through the shaft and jet

```bash
python -m hackallax.cad.nozzle_drawing
```

## Docs

- `docs/design-notes.md`: summary of the original design notes
- `docs/build-list.md`: parts plan with the materials on hand
- `docs/loss-minimization.md`: loss budget and what to change first
- `docs/bearing-608-2rs.md`: 608 bearing analysis and spin-down test
- `docs/nozzle.md`: nozzle profile, distance to the wheel, fitting connection
- `docs/materials-plan.md`: which material for which part, SLS PA12 wheel, the 9 pm SLS batch
- `docs/materials.md`: material comparison

Material and bearing catalogue values are marked `verified = false` where they could not be checked against the datasheet. Check them before relying on them.
