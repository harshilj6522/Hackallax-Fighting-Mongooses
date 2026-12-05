# Wiring gears and the generator into simulate

These steps were written without seeing `simulate.py`, `losses.py` or `config.py`, because GitHub's folder pages could not be fetched. Names marked "check" are guesses. Delete this file once the steps are done.

## 1. Confirm the two assumptions

- Ratio direction. Find where `simulate` turns the belt ratio into generator speed. If the generator speed is wheel speed / ratio, the ratio is a step-down, and `gears.GearPair.ratio` (z_gear / z_pinion) drops straight in. If it multiplies, use 1 / ratio. The README design log implies step-down, because a higher ratio let the wheel run faster.
- Load function signature. Find the call to `load_torque_fn` / `load_power_fn`. `generator.make_load_fns` returns functions of wheel speed in rad/s. If `simulate` passes generator speed, or rpm, or (t, omega), wrap them, for example `lambda t, w: tq(w)`.

## 2. config.py

Add dataclasses for the three new tables in `data/baseline-additions.toml` and load them with defaults, so an old toml without them still loads:

- `DriveConfig(type: str = "belt")`
- `GearsConfig`, with the fields of `gears.from_toml`
- `GeneratorConfig`, with the fields of `generator.from_toml` plus `load_ohm`

Then paste the tables into `baseline.toml` and delete `baseline-additions.toml`.

## 3. losses.py

Keep the belt function as it is. Add next to it:

```python
from hackallax.gears import GearPair

def gear_mesh_loss_torque(pair: GearPair, torque_out_at_wheel):
    """Wheel torque lost in the mesh, constant-fraction model."""
    return pair.loss_torque_at_wheel(torque_out_at_wheel)
```

## 4. simulate.py

Where the belt loss is applied (check):

```python
if cfg.drive.type == "gears":
    pair = gears.from_toml(vars(cfg.gears))
    drive_loss = pair.loss_torque_at_wheel(load_torque)
    ratio = pair.ratio
else:
    drive_loss = <existing belt loss>
    ratio = <existing belt ratio>
```

With `drive.type = "belt"` the output should still be about 495 W average, 740 W best 1 s and 8,700 rpm. Check that before changing anything else.

## 5. Runs to report

1. `drive.type = "gears"`, 16/80, placeholder generator, 20 ohm.
2. `drive.type = "gears"`, 18/30, treadmill example (Ke 26 V/krpm, Rw 1.5 ohm, load 21.8 ohm). Use `generator.make_load_fns(m, 5/3, 21.8, mesh_loss_fraction=0.038)`. Don't apply the mesh loss twice, since `make_load_fns` already includes it in the torque.

For each run, record the 30 s average, best 1 s, peak wheel rpm, and the generator rpm, voltage and current at the best 1 s. Put them in the README table and `docs/gears.md`, labelled with the drive loss, the generator model and the windage case.

## 6. Tests to add

- The belt config reproduces 495 / 740 W (within about 2%).
- A gears run with friction = 0 matches a belt run with zero belt loss.
- 16/80 with the placeholder lands within about 3% of the steady-state estimate (about 755 W best 1 s).
