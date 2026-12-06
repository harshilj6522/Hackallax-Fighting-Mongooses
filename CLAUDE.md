# Notes for Claude

This repo holds sizing and simulation tools for a Hackallax entry: a compressed-air Pelton wheel driving a brushed DC generator. Start with `README.md`. Its "Current design" table and "Design log" explain every decision so far and which module backs each number.

## Working in this repo

- Python package `hackallax` (numpy, scipy, matplotlib). CAD scripts in `hackallax/cadgen/` need CadQuery (`pip install -e ".[dev,cad]"`).
- Run the tests with `python -m pytest -q` before committing. Tests that check against the original design notes use `config.notes_config()`, not the baseline.
- The design lives in `hackallax/data/baseline.toml`. Change it there, then rerun `python -m hackallax.simulate` and `python -m hackallax.cadgen.nozzle_drawing` so `cad/nozzle/` matches.
- The final mechanical CAD is the team's SolidWorks assembly in `cad/final/` (mainAssmFINAL). Superseded CAD is in `cad/archive/` (see its README); scripts for those parts write there.
- Units are SI inside the package. The CAD modules work in mm.
- When the design changes, update the README "Current design" table and add to the design log, with the reasoning and numbers. Keep `docs/` consistent with the baseline.
- Material and bearing datasheet values are marked `verified = false` where they were not read from the source. Don't present them as checked.
- Work on `main` unless asked otherwise; commit and push when a piece of work is done and tested.

## Team setup and constraints

- Supply: 15 gal tank at 225 psig, no compressor. A 120 psig regulator at the tank, then a 1/4 in hose and quick-connects (5 mm minimum bore) to the engine. The nozzle takes a 1/4 NPT male quick-connect plug.
- Score: electrical power into the load, 30 s average and best 1 s. Another team member owns the generator and electronics (`electronics`).
- On hand: FDM PA6-CF, PPA-CF and PLA (Bambu H2S), an SLS printer with PA12 only, 608 bearings, 8 mm linear rod and holders, 1/4 in pneumatic connectors and plastic line, 1/8 in laser-cut aluminum sheet, bolts, sandpaper, files.
- No belt is available. The drive is a laser-cut aluminum spur gear pair, 19/98 (5.16:1, 117.26 mm centers) on 4+3 plates, the 19T pinion bolted to an outer wheel flange and the 98T gear keyed on the dyno spline (`cad/final/gears/`), modelled in `gears` with the mesh loss applied in `losses`/`simulate` (`[drive] type = "gears"` in the baseline).
- The generator is the Baldor 2 hp dyno motor into one 10 ohm resistor (`electronics`, `docs/electronics.md`). The challenge only allows the four dyno motors.
- Open measurements are listed at the end of the README.

## Writing style for docs and replies

Plain, specific prose. Sentence-case headings. No marketing tone, no "It's not X, it's Y", no bold-first bullet lists, few em dashes, no stacked rhetorical questions or announcing what a section will do. Give numbers with their assumptions and say which are guesses.
