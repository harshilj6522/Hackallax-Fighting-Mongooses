# Final CAD: mainAssmFINAL

This is the build design: the team SolidWorks assembly by Jack Koller, committed 2026-12-05 as `mainAssmFINAL.zip`.

| Path | Contents |
| --- | --- |
| `mainAssmFINAL.zip` | The assembly exactly as delivered |
| `solidworks/` | The same files unzipped. Open `mainAssm.SLDASM`. |
| `mainAssmFINAL.step` | Full assembly as STEP AP214, exported from Fusion after importing the zip (2026-12-06). Use it in tools without SolidWorks. |
| `gears/` | Laser-cut profiles `pinion_19T.step` and `gear_98T.step`, with the gear geometry and mesh notes |
| `gaskets/` | Housing gaskets: Jack's `frontGasket.DXF` and `backGasket.DXF` (inches) and `frontGasket_mm.svg` / `backGasket_mm.svg` (1:1 mm, text removed, for Cricut Design Space) |

The assembly also contains a second copy of `Motor Mount Geometry` at the old 113 mm position (top-level `Motor Mount Geometry.step:2`). It overlaps the real motor and should be deleted or ignored; the STEP keeps it because it is part of the delivered file.

## Parts and key dimensions

Measured in Fusion from the imported assembly. Wheel axis on Z through the origin, motor axis at (0, -117.4 mm).

| Part | Key dimensions |
| --- | --- |
| `Modular_Pelton_217p5OD_24B_R9` | 24 bolt-on buckets (`Bucket_6-32_RELIEF_TIGHT_R8_PRINT_24`, two 6-32 x 1/2 socket caps and nuts each) on `Metal_Disc_182p5OD_1over8in_R9`, 182.5 mm x 3.2 mm aluminum, 16 mm bore. 217.5 mm over the bucket tips. |
| `housingMain` | Ring 31.75 mm wide (Z = -15.875 to +15.875) with a gear-side extension to Z = -49.7; two 6.35 mm walls; D shape 273.05 x 266.7 mm; 10 bolt holes (7.70 mm in the ring, 5.5 mm in the walls); 608 seats 21.8 mm |
| `4648K304` (x2) | 608-size ball bearing, 8 x 22 x 7 mm, 440C, one in each wall |
| `shaft` | 8 mm x 127 mm |
| `wheelFlange` (x2) | 32 mm disc 2.9 mm thick, 15.8 mm boss, 8 mm bore, 12.9 mm long. Inner one carries the wheel disc; outer one (outside the gear-side wall) carries the pinion. |
| `nozzle2` | 11.1 mm inlet bore (7/16 in tap drill for 1/4 NPT), 5.0 mm throat, exit face curved to the wheel |
| `pinion_19T` | Module 2, 20 deg, +0.25 shift, 43.0 / 34.0 mm tip / root, 4 x 1/8 in plates (12.7 mm), 16 mm bore, 3 x 3.4 mm on a 24 mm circle |
| `gear_98T` | Module 2, 20 deg, -0.12 shift, 199.5 mm tip, 35.4 mm bore, 2 x 1/8 in plates (6.35 mm). The repo gear model (`gears.py`, baseline) assumes 3 plates. |
| `gear-connector`, `gear-connector-2` | 63.5 mm OD, dyno spline socket 32.5 / 28.5 mm with six slots; 16.0 mm and 12.7 mm thick; the gear is clamped between them |
| `gearbox` | 6.35 mm plate joining the housing extension to the dyno face; sets the centers at 117.4 mm |
| `Motor Mount Geometry` | Organizers' dyno face and spline (see `../dyno/`) |

Drive: 98/19 = 5.16:1, design centers 117.26 mm, set at 117.4 mm in the assembly.

## Clash and tolerance check (2026-12-05)

Full rotation in 5 deg steps with the gear turning at 19/98: no clashes between moving and fixed parts. Smallest gaps: buckets to housing shroud 1.87 mm, buckets to nozzle 2.37 mm, gear-connector-2 to the gear-side wall 0.85 mm (axial), connectors to motor mount screws 1.6 mm.

Found in the nominal model:

- The pinion and the connectors sit at placement angles that overlap the gear and the spline. Rotated into mesh (pinion +12.73 deg) they clear. This is a mate issue only.
- The outer flange boss end touches the stationary bearing shield. Turn the boss end to 11 mm OD for the last 1 mm, or add an 8 x 11 mm washer.
- The 608 seats are 21.8 mm for 22.0 mm bearings, a 0.2 mm press fit in a printed housing. Print 21.9 to 22.0 mm and test on a coupon.
- With the connector lined up, a 0.35 mm band still overlaps the spline root fillets. Chamfer the connector bore 0.5 mm on the dyno side, or move it 0.4 mm out.

Backlash at 117.4 mm: 0.106 mm at the pitch circle (0.32 deg of pinion). Teeth cut 0.1 mm fat bind below about 117.8 mm; 0.1 mm thin teeth give 0.53 mm. Contact ratio 1.55 at 117.4 mm, about 1.0 with thin teeth at 118.4 mm. Set the centers by feel (0.1 mm paper, check a full gear turn) rather than to the number.
