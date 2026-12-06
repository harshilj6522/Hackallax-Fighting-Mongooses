# CAD

| Folder | What it holds | Status |
| --- | --- | --- |
| `final/` | Team SolidWorks assembly mainAssmFINAL (Jack, 2026-12-05): zip as delivered, unzipped parts, full-assembly STEP, gear profiles, housing gaskets | Final. Build from this. |
| `dyno/` | Organizers' dyno face (`Motor_Mount_Geometry.step`) and spline (`Spline_Geometry.step`) | Reference, from the organizers |
| `nozzle/` | Nozzle section drawing and STEP from `python -m hackallax.cadgen.nozzle_drawing` | Matches `nozzle2` in the final assembly (5.0 mm throat) |
| `archive/` | Earlier designs replaced by the final assembly | Reference only. See `archive/README.md`. |

Units are mm. The final assembly puts the wheel axis on Z through the origin, the gear-side housing wall toward -Z and the dyno motor below the wheel at (0, -117.4 mm).
