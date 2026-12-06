# Archived CAD

These files are kept for reference. None of them is the build design. The final design is `../final/` (mainAssmFINAL).

| Folder | Files | Replaced by |
| --- | --- | --- |
| `team-cad-earlier/` | `mainAssm.zip` (first team assembly, 15T pinion at 113 mm), `Pelton.zip` (wheel subassembly; its bucket and disc parts are identical to the ones in mainAssmFINAL), `Pelton_Wheel.SLDPRT` (one-piece wheel; its buckets face away from the jet) | `../final/mainAssmFINAL.zip` |
| `gears/` | `pinion_15T.step` (15/98 at 113 mm) | `../final/gears/pinion_19T.step` (19/98 at 117.26 mm, root clears the outer flange disc) |
| `spline-hub/` | `spline_hub.step`, `spline_hub.png` (printed hub carrying the dyno socket, from `hackallax.cadgen.spline_hub`) | The two gear connectors in the final assembly, which key the 98T gear on the dyno spline |
| `frame/` | `mount_plate`, `housing_gear_wall`, `housing_far_wall` (STEP and DXF), `engine_stack.png`, `frame_plates.png` (from `hackallax.cadgen.frame`) | `housingMain` and `gearbox` in the final assembly |
| `one-piece-bucket/` | `pelton_bucket.step`, `pelton_bucket_pair.step`, `pelton_bucket_drawing.png` (from `hackallax.cadgen.pelton_bucket`) | 24 bolt-on buckets, `Bucket_6-32_RELIEF_TIGHT_R8_PRINT_24` in the final assembly |
| `bolt-on-bucket-m4/` | `bolt_on_bucket.step`, `bolt_on_bucket.png`, `bucket_plate.dxf` (M4 sandwich joint, from `hackallax.cadgen.bucket_mount`) | The 6-32 bolt-on buckets on the 182.5 mm disc in the final assembly |

The scripts named above still run and write into these folders, so the archived parts can be regenerated if needed. The matching notes are in `../../docs/archive/`.
