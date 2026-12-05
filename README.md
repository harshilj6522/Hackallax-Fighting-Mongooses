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

## Docs

- `docs/design-notes.md`: summary of the original design notes
- `docs/build-list.md`: parts plan with the materials on hand
- `docs/loss-minimization.md`: loss budget and what to change first
- `docs/bearing-608-2rs.md`: 608 bearing analysis and spin-down test
- `docs/materials.md`: material comparison

Material and bearing catalogue values are marked `verified = false` where they could not be checked against the datasheet. Check them before relying on them.
