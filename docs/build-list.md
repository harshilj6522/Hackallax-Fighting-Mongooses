# Build list

Parts plan for the impulse wheel using the materials and parts the team has on hand. Numbers come from the `hackallax` tools (baseline config, nominal losses) unless stated. The generator, load and wiring belong to the electronics side and are only mentioned where they touch the mechanical build.

On hand:

- Printers on demand: PA6-CF, PPA-CF, regular PLA (FDM)
- SLS printer slot at 9 pm: PA12 only
- Bearings (608-2RS), linear rod and rod holders, 1/4 in pneumatic connectors and plastic line
- 1/8 in laser-cut aluminum sheet, bolts
- Sandpaper, files

## Summary of decisions

| Part | Make it from | Why |
|---|---|---|
| Pelton wheel (disc, rim ring and buckets in one piece) | SLS PA12, 9 pm slot | Bucket cups print without supports, strength is the same in every direction, and the cup surface starts smoother than FDM. |
| Backup wheel | PA6-CF FDM Turgo, printed flat | Turgo blades print flat with almost no support. PA6-CF has the highest in-plane strength of what's on hand. |
| Wheel hub and bearing seats | Laser-cut aluminum plates bolted through the wheel | A printed bore creeps and loosens at speed. Aluminum holds the 22 mm bearing fit. |
| Shaft | Linear rod, held still in the rod holders (dead shaft) | The hardened rod is hard to cut or drill for a drive, so let the wheel spin on bearings around a fixed rod. |
| Bearings | Two 608s, seals pulled, grease washed out, light oil | About 25 W of drag at 10k rpm as delivered, about 5 W cleaned and oiled. |
| Gears (16-tooth pinion, 97-tooth gear) | Laser-cut 1/8 in aluminum, 4 plates pinion and 3 plates gear, pinned and bolted | No belt is available; see `docs/gears.md`. |
| Frame side plates, nozzle bracket, generator plate | 1/8 in aluminum | Flat, stiff, cut accurately. |
| Containment band | Stacked laser-cut aluminum rings | See the containment section. |
| Housing and shroud around the bucket path | PLA | Low stress. The shroud is worth about 70 W of run average in the model. |
| Jigs (nozzle alignment gauge, balancing stand parts, drill guides) | PLA | Quick and cheap. |
| Nozzle | Brass or aluminum 1/4 NPT fitting, drilled | Sees full tank pressure. Don't print it. |

## Wheel

Print the Pelton in SLS PA12 in the 9 pm slot. Put two wheels in the batch if they fit, since the slot is a scheduled one-shot. Add a balancing test disc and a spare set of buckets if the wheel design allows separate buckets.

Recommended bucket (STEP files and drawing in `cad/archive/one-piece-bucket/`, superseded by the bolt-on buckets in `cad/final/`; built by `hackallax/cadgen/pelton_bucket.py`):

- 5.0 mm nozzle throat with the 120 psig regulator (4.0 mm without it), 7 mm design jet.
- 24 buckets on a 200 mm pitch diameter, pitch 26.2 mm, tip diameter 217.5 mm.
- Bucket width 28 mm (4.0 jet d), radial length 17.5 mm (2.5 d), cup depth 7 mm (1.0 d), wall 2 mm.
- 165 deg bucket (15 deg lip exit angle), 30 deg splitter, notch 8 mm wide and 4.5 mm deep from the tip.
- About 2.0 g per bucket in PA12 including the root block.
- Narrower and fewer buckets than the textbook 4.5 d and Tygun count, because bucket windage dominates the losses. 24 buckets still intercept the whole jet up to U/c = 0.5. With this bucket the simulator gives about 456 W average and 1,030 W best 1 s (nominal windage, 20 ohm placeholder load).

Strength:

- The simulated run peaks at about 7,000 to 8,000 rpm (U = 74 to 86 m/s).
- Allowable rim speed at a safety factor of 3, conditioned: about 110 m/s for SLS PA12 and 119 m/s for PA6-CF.
- Both materials cover normal running. They don't cover a runaway (see containment).
- PPA-CF is not in the material database yet. Add its datasheet values to `hackallax/data/materials.toml` before using it for the wheel.

Finish:

- Sand the inside of each bucket cup and the splitter ridge. Smoother cups raise the bucket's velocity retention factor k. The loss model puts this at roughly 25 W of run average for sanded FDM; SLS starts smoother, so expect less.
- Keep the splitter ridge sharp and centred.
- Balance on the rod before the first run. ISO G6.3 at these speeds allows only about 0.02 g at the rim. Remove material at the heavy spot with sandpaper or a file on the back of the rim, not inside the buckets.

## Rotating assembly (dead shaft)

Clamp the linear rod still in two rod holders bolted to the aluminum side plates. The wheel, its aluminum hub plates and the pulley turn together on two 608 bearings riding on the rod.

Bearing seat:

- On each side of the wheel, one 1/8 in plate with a 22 mm bore holds the bearing outer ring.
- A second plate with an 18 to 19 mm hole behind it acts as the shoulder.
- Two plates are 6.35 mm thick against the 7 mm bearing width, so the bearing stands 0.65 mm proud. That's fine.

Fits:

- Laser-cut holes come out slightly tapered and off-size. Ask for the 22 mm bores about 0.1 to 0.2 mm under size, then file or sand to a light press or snug push fit. Retaining compound (Loctite 641 or similar) is the fallback if a bore comes out loose.
- The rod is normally ground h6, which gives a slip fit in the 608 inner ring. That's fine for a stationary shaft.

Axial location and preload:

- Put a spacer tube or printed sleeve between each rod holder and the bearing inner ring.
- A light wave washer or a few thin shims on one side gives 10 to 20 N of preload. The wheel-side bearing is lightly loaded enough to skid at 10k rpm without it.

Mounting the wheel:

- Through-bolt the hub plates, the printed wheel disc and the pulley with at least four bolts on a circle of about 22 mm radius or larger.
- Don't rely on any press fit into the plastic.

Bearing prep:

- Pull both seals (or keep one on the outboard side), flush with IPA or naphtha, and oil with a light spindle or machine oil.
- Spin-down test the batch of 20 and keep the two with the lowest drag. The procedure is in `bearing-608-2rs.md`.

The rod diameter is assumed to be 8 mm, matching the 608 bore. If it's a different size, the bearing choice changes.

## Gear drive

No belt is available, so the drive is a spur gear pair laser cut from the 1/8 in aluminum sheet (`docs/gears.md`).

- 16-tooth pinion bolted to the wheel hub, 96-tooth gear carrying the generator's 6-slot spline socket. That gives 6:1 (wheel rpm / generator rpm), chosen with the Baldor 2 hp and one 10 ohm resistor.
- Module 2, 20 deg pressure angle, 16/97 teeth on 4+3 plates (pinion+gear), 113 mm between shafts, 198 mm gear outside diameter, +0.1/-0.1 profile shift. 17/86 (5:1, 103 mm centers) is the fallback.
- Four pinion plates and three gear plates, cut in one nest so the teeth line up. Pin and bolt each stack.
- Gear bay outside the gear-side wall: an outer plate on spacers carries the rod support and the generator face, cut in one job. Slot the generator holes about ±1 mm along the line of centers for 0.1 to 0.15 mm backlash. The generator's weight goes into a cradle to the base. Layout in `docs/gears.md`.
- Grease the mesh and check the flanks between runs. Contact stress is above aluminum's yield, so expect wear.

The tooth force, about 53 to 60 N at peak power, is now the largest load on the wheel bearings. That's less than the old belt tension.

## Air path

The supply is a 120 psig regulator at the tank, then the hose and the quick-connect. The quick-connect's 5 mm bore is the narrowest point. Anything narrower downstream becomes the new choke and costs power. The table below was worked out before the regulator was known (unregulated blowdown, 3.5 and 4.0 mm throats). The same point holds with the regulator: a narrow line costs power. `docs/nozzle.md` has the regulated numbers and the 5.0 mm throat.

Simulated run, nominal losses, 20 ohm placeholder load:

| Air path | Throat 3.5 mm avg / best 1 s | Throat 4.0 mm avg / best 1 s |
|---|---|---|
| Quick-connect straight into the nozzle | 379 / 760 W | 410 / 915 W |
| Quick-connect plus 1/4 in OD plastic line (about 4.3 mm ID) | 330 / 633 W | 338 / 696 W |
| Quick-connect plus 6 mm ID line | 365 / 723 W | 390 / 850 W |

So:

- Screw the nozzle body directly onto the inlet fitting with no plastic line in between. If a line is needed to reach the wheel, use the largest bore available and keep it short.
- With the regulator, a 5.0 mm throat is best (about 394 W average, 593 W best 1 s at 4:1 and nominal windage).
- Check the pressure rating printed on the plastic line and on any push-to-connect fittings before using them. Many polyurethane 1/4 in lines and push-to-connect fittings are rated below the 225 psig tank pressure. Nylon tubing is usually rated higher, but read the label.
- Design the nozzle body for full tank pressure in case the regulator fails open. Make it from brass or aluminum with a female 1/4 NPT port (see `docs/nozzle.md` and `cad/nozzle/nozzle.step`). Drill the 5.0 mm throat on a drill press so it's straight and centred, then lightly chamfer the inlet side. Use thread sealant on the NPT.
- The nozzle bracket is 1/8 in aluminum with slotted holes for about 2 mm of axial adjustment, so the jet can be set on the splitter ridge.
- Keep the nozzle tip 10 to 15 mm from the buckets.

## Frame and containment

Make the side plates, nozzle bracket and generator mounting plate from 1/8 in aluminum. Use slotted holes for the nozzle and for setting the gear center distance.

The run doesn't threaten the wheel. A runaway does:

- If a gear strips or the load goes open circuit, the wheel unloads. In the simulation it then climbs to about 8,700 rpm with high windage, 12,400 with nominal and 16,900 with low. Without windage it would reach about 37,000.
- The structures estimate puts burst near 16,700 rpm for a PAHT-CF wheel. PA12 is weaker.
- So with low windage a runaway reaches burst. Containment is needed.

A single 1/8 in sheet is far too thin. The burst estimate wants about 12 mm of 6061 in the radial direction.

What works with what's on hand:

- Laser-cut rings stacked axially and bolted together, about 15 mm wide radially. Nine rings give a band about 28 mm tall, enough to cover the wheel and bucket width.
- The ring wall is set by the cut width, not by the sheet thickness. Confirm the alloy; 5052 is common for laser cutting and is a little weaker than 6061.
- This is a rough energy estimate, so treat it as a minimum.
- Ask the electronics side never to leave the generator open circuit while the air is on. A dump resistor across the output does that.

Keep people out of the plane of the wheel during every spin test.

## PLA parts

- Housing walls and the stationary shroud that closes around the bucket path. Aim for a 1 to 2 mm radial gap.
- Exhaust vents of about 35 cm² total, so exhaust air leaves instead of recirculating into the buckets.
- Nozzle alignment gauge (a plug that sits in a bucket and shows the splitter line), balancing stand parts, and drill guides for the hub-plate bolt pattern.

Cold exhaust makes PLA more brittle, but these parts carry little load.

## Finishing

- **Sandpaper:** bucket cups, the splitter ridge, the PLA shroud inner face, and balancing.
- **Files:** bearing bores in the aluminum plates, deburring every laser-cut edge, and slot cleanup.

## Still needed or to confirm

- Grease for the gear mesh, dowel pins for the gear plate stacks, and the 10 ohm load resistor and 14 AWG wire (electronics side).
- Brass or aluminum 1/4 NPT fitting for the nozzle body, and thread sealant.
- Pressure ratings of the plastic line and connectors.
- Rod diameter, assumed 8 mm.
- Wave washer or shims for bearing preload, spacer tubes, IPA, light oil.
- Optional retaining compound for the bearing bores.
- PPA-CF datasheet values for the material database.
- Aluminum alloy of the laser-cut sheet.
- Generator armature inertia (electronics side). It changes spin-up time and the best 1 s window.
