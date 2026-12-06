# Gear pair

STEP files for the gear pair, one per gear. `gear_98T.step` and `pinion_15T.step` were exported from the Fusion document "Gear Box Assy" (2026-12-05); `pinion_19T.step` was built with CadQuery. The baseline is 19/98 (see the last section); `pinion_15T.step` is now in `cad/archive/gears/`. The same 19T and 98T parts are in the team assembly (`../solidworks/`).

Both files are in the coordinates of `cad/dyno/Motor_Mount_Geometry.step`: the dyno spline axis is Z, the mount face is at Z = 12.54 mm, and the wheel axis is at (-113, 0) as in `cad/mount_plate.py`. Insert them at the origin to get the assembly back.

| File | Part | Notes |
| --- | --- | --- |
| `gear_98T.step` | 98-tooth gear on the dyno spline | Module 2, 20 deg, profile shift -0.12. Three 1/8 in plates, Z = 17.74 to 27.27 mm. Six 36 mm lightening holes on a 124 mm circle. About 0.59 kg in aluminum. |
| `pinion_15T.step` (archived, `cad/archive/gears/`) | 15-tooth pinion on the wheel hub | Module 2, 20 deg, profile shift +0.12. Four plates, Z = 16.15 to 28.85 mm, centred at (-113, 0). Bore 10 mm and 3 x M3 on an 18 mm circle are placeholders until the wheel hub pattern is set. |

The 15/98 pair was 6.53:1, at the same 113 mm centers as 16/97. With the Baldor 2 hp and one 10 ohm resistor the run gives about 495 W average and 740 W best 1 s, against 486 W and 733 W for 16/97 (simulate with the gear loss, nominal windage).

The 98-tooth gear keys straight onto the dyno spline with no printed hub. Its bore is a light press fit: slots 6.96 mm (hub teeth 7.00 mm), minor diameter 27.98 mm (hub 28.00 mm), major diameter 32.30 mm kept clear of the tooth tips, and 0.6 mm chamfers at the slot corners to clear the hub's 0.5 mm root fillets. The laser holds about 0.1 mm, so cut the bore about 0.2 mm undersize and file each plate to a firm hand push fit on a printed copy of the hub. Whether a press fit on the organizers' hub is allowed has not been asked; the fallback is a zero-clearance slide fit (7.00 mm slots, 28.00 mm minor).

Modelling limits: the teeth below the base circle are straight radial lines with no trochoid root fillet (add about 0.8 mm before cutting), the pair is drawn at zero backlash (set 0.1 to 0.15 mm on assembly), and the gear has no axial stop yet. About 2 mm is left between the gear and a 1/8 in plate on the mount face, so M5 heads on the 130 mm circle need to be countersunk.

For laser cutting, take one plate profile from each file (the faces are identical through the thickness) and cut it 3 times for the gear and 4 times for the pinion.

## 19-tooth pinion for the outer flange (2026-12-05)

`pinion_19T.step` is the baseline pinion (19/98 in `baseline.toml` since 2026-12-05). It replaces `pinion_15T.step`, because the team mounts the pinion on a second wheel flange outside the housing wall. That flange copies Jack's `wheelFlange` (32 mm disc 2.9 mm thick, 15.8 mm boss, 8 mm bore). The 15T root (25.5 mm) is smaller than the 32 mm disc, so the 98T tips would hit the disc. The 19T root clears it.

| Feature | Value |
| --- | --- |
| Teeth, module, angle | 19, 2, 20 deg |
| Profile shift | +0.25 (no undercut; 19 teeth need -0.11 or more) |
| Pitch / tip / root diameter | 38.0 / 43.0 / 34.0 mm |
| Thickness | Four 1/8 in plates, Z = 16.15 to 28.85 mm |
| Bore | 16.0 mm, slip fit on the 15.8 mm flange boss |
| Bolt holes | 3 x 3.4 mm on a 24 mm circle at 90, 210 and 330 deg, M3 with nuts on the boss side |
| Mass | about 32 g in aluminum |

It meshes with the existing `gear_98T.step` (shift -0.12) unchanged. The shifts sum to +0.13, so the centre distance grows to 117.26 mm at a 20.34 deg working angle. The file is centred at (-117.26, 0) and turned half a pitch so it meshes with the gear as placed: a solid intersection check against `gear_98T.step` gives zero overlap. Set about 117.4 mm on assembly for backlash. Contact ratio 1.62, tip-to-root clearance 0.5 mm both ways, and 1.5 mm from the 98T tips to the 32 mm flange disc.

The ratio drops to 98/19 = 5.16. With the Baldor 2 hp and one 10 ohm resistor the run gives about 442 W average and 677 W best 1 s at about 6,230 rpm wheel, against 495 W and 740 W for 15/98 (`electronics.run`, nominal windage). The pinion bending margin rises from +110% to +138% (`gears.GearPair`, 822 W at 7,620 rpm). The mount plate wheel-rod hole moves to 117.3 mm from the motor axis. `simulate` on the baseline gives 447 W average and 683 W best 1 s at 6,256 rpm wheel.

The same modelling limits apply: straight radial flanks below the base circle (17.85 mm radius) with no root fillet, and zero backlash as drawn.
