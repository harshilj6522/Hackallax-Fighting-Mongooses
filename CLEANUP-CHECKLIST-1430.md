# Cleanup checklist

Status as of this session. The repo code and docs could not be read (no ZIP, and GitHub folder pages are blocked), so everything below that needs a repo file is still open.

## Done

- [x] `hackallax/gears.py` rebuilt. Lewis bending with Barth cast Kv, contact stress, Buckingham mesh loss (f = 0.17, guess), bearing load. Reproduces +67% / +78% / +18%, 3.4% / 3.8%, 53 to 60 N and 310 to 410 MPa.
- [x] `hackallax/generator.py` rebuilt. DC machine, b = Ke² / (N² (Rw + RL)), ratio window, `make_load_fns` (functions of wheel rad/s, with the mesh loss included).
- [x] 22 tests in `test_gears.py` and `test_generator.py`. Standalone, numpy only. Not yet run against the full repo.
- [x] README edited from the current `main`: gears, PA6-CF shroud, ~79 psig, 740 W vs 590 W, PA12 margin, runaway, a gears and generator matching entry, the bearing load, modules, docs list.
- [x] `docs/gears.md` written.
- [x] `[drive]`, `[gears]` and `[generator]` tables drafted in `data/baseline-additions.toml`. Drive is still belt; all values verified = false.

## Needs the repo files

- [ ] Run `python -m pytest -q` on the full repo with the new files overlaid. Don't overwrite `__init__.py`.
- [ ] Confirm the ratio direction and the `load_torque_fn` signature in `simulate.py` (INTEGRATION.md step 1).
- [ ] Add the config dataclasses, merge the toml tables, add the gear loss to `losses`/`simulate` (INTEGRATION.md steps 2 to 4).
- [ ] Check that `baseline.toml` has wheel material PA6-CF and the shroud on.
- [ ] Do the two full runs (16/80 placeholder, 18/30 treadmill example) and replace the steady-state estimates in the README and `docs/gears.md`.
- [ ] Add the tests in INTEGRATION.md step 6.
- [ ] Update `CLAUDE.md`, which still says the gear work is in progress and that the baseline says belt.

## Docs to bring in line

- [ ] `docs/materials-plan.md`: the README described it as covering the "SLS PA12 wheel" and "the 9 pm SLS batch". The wheel is now PA6-CF with SLS PA12 as the backup. The shroud is PA6-CF, not PLA. Add the gear plates (aluminum) and say a printed gear is a fallback only.
- [ ] `docs/build-list.md`: remove the GT3 belt and pulleys. Add the two gears (16/80 or 18/30, 1/8 in sheet, 3+3 plates), plate pins or bolts, a slotted generator mount for the center distance, grease, and the fixed load resistor.
- [ ] `docs/loss-minimization.md`: replace the belt loss line with the gear mesh loss (3.4 to 3.8%, f = 0.17 guess) and add winding loss as a matching issue (40% efficient at the wrong ratio, 93% at the right one).
- [ ] `docs/bearing-608-2rs.md`: replace belt tension with the 53 to 60 N tooth force. Recheck the bearing friction at that load.
- [ ] `docs/nozzle.md`: change any "79 to 100 psig" to about 79 psig at the start. Check that the table matches 5.0 mm throat, 5.83 mm exit, 12 mm standoff.
- [ ] `docs/design-notes.md`: this is a summary of the original notes, so leave its numbers alone. Add one line pointing to the README for what changed (belt to gears, PLA to PA6-CF).

## Measurements still needed

- [ ] Motor Ke: open-circuit volts at a known rpm (drill or lathe plus a tachometer). Motor Rw: a 4-wire reading, or a locked-rotor V/I at low current.
- [ ] Hose pressure-decay test, fed to `supply.fit_restriction`, to replace Cd 0.7.
- [ ] Bare-wheel spin-down, for windage. This sets the target speed and so the drag b.
- [ ] Regulator outlet gauge at full flow (about 53 SCFM).
- [ ] Plate alloy (6061-T6 assumed, 96.5 MPa allowable).
