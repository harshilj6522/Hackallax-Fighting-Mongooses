# Gearbox assembly (proposal)

`gearbox_assy.step` is exported from the Fusion document "Gear Box Assy" (2026-12-05). It is a proposal from the electronics side and does not match the baseline yet: `baseline.toml`, `gears.py` and `docs/gears.md` still describe 16/97 with the printed spline hub.

Contents:

| Component | Source | Notes |
| --- | --- | --- |
| Motor, Motor Mount, Spline | `cad/dyno/Motor_Mount_Geometry.step` (organizers) | Unchanged. The spline axis is the model Z axis; the mount face is at Z = 12.54 mm. |
| Gear 98T | new | Module 2, 20 deg, profile shift -0.12. Three 1/8 in plates, Z = 17.74 to 27.27 mm. Six 36 mm lightening holes on a 124 mm circle. |
| Pinion 15T | new | Module 2, 20 deg, profile shift +0.12. Four plates, Z = 16.15 to 28.85 mm, centred at (-113, 0), the wheel axis in `cad/mount_plate.py`. Bore 10 mm and 3 x M3 on an 18 mm circle are placeholders until the wheel hub pattern is set. |

The pair is 15/98, 6.53:1, at the same 113 mm centers as 16/97. With the Baldor 2 hp and one 10 ohm resistor the run gives about 495 W average and 740 W best 1 s, against 486 W and 733 W for 16/97 (simulate with the gear loss, nominal windage).

The 98-tooth gear keys straight onto the dyno spline with no printed hub. Its bore is a light press fit: slots 6.96 mm (hub teeth 7.00 mm), minor diameter 27.98 mm (hub 28.00 mm), major diameter 32.30 mm kept clear of the tooth tips, and 0.6 mm chamfers at the slot corners to clear the hub's 0.5 mm root fillets. The laser holds about 0.1 mm, so cut the bore about 0.2 mm undersize and file each plate to a firm hand push fit on a printed copy of the hub. Whether a press fit on the organizers' hub is allowed has not been asked; the fallback is a zero-clearance slide fit (7.00 mm slots, 28.00 mm minor).

Modelling limits: the teeth below the base circle are straight radial lines with no trochoid root fillet (add about 0.8 mm before cutting), the pair is drawn at zero backlash (set 0.1 to 0.15 mm on assembly), and the gear has no axial stop yet. About 2 mm is left between the gear and a 1/8 in plate on the mount face, so M5 heads on the 130 mm circle need to be countersunk.
