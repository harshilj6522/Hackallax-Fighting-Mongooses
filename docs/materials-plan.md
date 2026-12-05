# Materials plan for the build

Yes, print the Pelton wheel in SLS PA12. At the peak simulated run speed (8,261 rpm, rim 87 m/s) the rim ring, the governing part, has +9 % margin at safety factor 3 for HP MJF PA12 conditioned (+18 % for EOS PA 2200), and the estimated burst speed is about 14,900 to 15,600 rpm. That covers normal running and a runaway with high or nominal windage (8,700 and 12,400 rpm). It does not cover a low-windage runaway (16,900 rpm), so the containment band is still needed.

Before the 9 pm slot, confirm that the wheel fits the SLS build chamber. The bucket tip diameter is 217.5 mm and the buckets are 28 mm wide. A 165 x 165 mm chamber (Fuse-class printers) will not take it flat, and an upright or diagonal placement has to be checked in the print preparation software.

Numbers come from `structures.check_rotor`, `materials.design_allowable` / `max_rim_speed`, `nozzle_layout.body_stress` and `simulate`, with 24 buckets of 2.0 g in PA12 and the bucket mass scaled by density for the other materials. None of the material data is verified against a datasheet (see the last section).

## Wheel numbers by material

Conditioned (about 50 % RH), XY strength, safety factor 3. Burst is when the rim ring reaches the knocked-down strength with no safety factor. The last three columns give that strength divided by the ring stress at each runaway speed, so anything under 1.0 bursts.

| Material | Rim ring margin at 8,261 rpm | Burst estimate, rpm | Strength / stress at 8.7k / 12.4k / 16.9k rpm | Printed mass, g | Wheel J, 1e-4 kg m2 |
|---|---|---|---|---|---|
| HP MJF PA12 (SLS) | +9 % | 14,900 | 2.95 / 1.45 / 0.78 | 248 | 15.3 |
| EOS PA 2200 (SLS) | +18 % | 15,600 | 3.20 / 1.58 / 0.85 | 229 | 14.0 |
| Bambu PA6-CF (FDM) | +28 % (dry +96 %) | 16,200 (dry 20,100) | 3.45 / 1.70 / 0.92 | 268 | 16.5 |
| Bambu PPA-CF (FDM) | +140 % | 22,200 | 6.49 / 3.19 / 1.72 | 308 | 18.9 |
| Bambu PLA Basic (FDM) | -34 % (fails) | 11,600 | 1.79 / 0.88 / 0.47 | 305 | 18.7 |

The disc and bucket roots have more margin than the ring for every material except PLA (disc -21 %, PLA fails there too). Bucket root stress in PA12 is 4.0 MPa against a 12.2 MPa allowable.

These FDM numbers use in-plane strength only. The model does not see the layer weakness across the bucket cups and splitter, which are built up in Z when the wheel is printed flat (Z strength: PA6-CF 48 MPa, PPA-CF 57 MPa with 0.9 % elongation). A Pelton bucket cup also needs supports in FDM, and the support scars land in the cup where the flow is. SLS has neither problem: the powder supports the cups, and PA12 strength is close to the same in every direction.

Inertia hardly matters. Swapping the wheel material changes the simulated run by 2 W average and at most about 25 W best 1 s (PA 2200 1,045 W best 1 s, PPA-CF 1,010 W), because the wheel inertia is similar and the generator armature inertia is not yet known.

Bucket finish matters more. With the parametric bucket k model, an as-printed SLS cup gives about 474 W average / 1,070 W best 1 s, against 456 / 1,032 W for 0.2 mm FDM layers. Sanding the cups gives about 484 / 1,090 W and a polished coat about 489 / 1,101 W. Treat these as rough; k itself is a guess for air.

## Material for each part

| Part | Use | Backup | Avoid | Reason |
|---|---|---|---|---|
| Wheel (disc, rim, buckets in one piece) | PA6-CF FDM on the H2S (team plan) | SLS PA12 from the 9 pm slot; PPA-CF FDM | PLA | At the 5:1 belt with the housing the wheel peaks at about 8,700 rpm. PA6-CF rim ring: 13.5 MPa against 15.5 allowed when moisture-conditioned (+15 %) and 23.8 dry (+76 %), burst about 16,200 rpm conditioned. SLS PA12 is marginal at this speed (12.5 against 12.2 conditioned, a warn at safety factor 3), so it moves to backup. PPA-CF has the most margin but is brittle across layers. FDM cups need supports, or the split-wheel print described below. PLA fails at run speed. |
| Nozzle body | Brass or aluminum 1/4 NPT fitting, drilled (as in the build list) | SLS PA12 blank, throat reamed, sealed | Any FDM, PLA in particular | Full tank pressure gives 3.8 MPa hoop at the NPT thread root and 3.1 MPa at the throat (225 psig if the regulator fails open; 22 mm body and the tip). PA12 allows 12.2 MPa, so stress is fine. Leakage, thread wear and the tapered thread splitting the body are the real risks. FDM layers leak along the seams. |
| Wheel-side belt pulley (24 tooth GT3, 22.9 mm pitch diameter) | PPA-CF FDM | PA6-CF FDM, or a PA12 pulley from the SLS batch | PLA | Turns with the wheel at up to about 8,700 rpm. About 80 N effective belt pull at peak, 110 to 160 N on the shaft once belt pre-tension is added. Its teeth are small (3 mm pitch) and need the stiffest material: PPA-CF modulus is 11.8 GPa against 1.7 GPa for PA12. PPA-CF HDT is 227 C at 0.45 MPa, and PPA absorbs less water than PA6. Print flat so the tooth profile lies in XY. |
| Generator-side belt pulley with the 6-slot spline socket (120 tooth GT3, 114.6 mm pitch diameter) | PA6-CF FDM | PPA-CF FDM | PLA | About 1,740 rpm and about 4.7 N m. Large and slow, so stiffness matters less than toughness. PA6-CF is tougher than PPA-CF, and the spline socket in the same part takes the generator torque. Fits the H2S bed easily. |
| Belt | Bought GT3 timing belt (9 mm wide as a starting point) | HTD 3M | Printed belts | Not a printed part. Check the width against the maker's power chart for about 0.8 kW at 10 m/s. |
| Hub spacers and sleeves | SLS PA12 (in the batch) or PPA-CF | PA6-CF | PLA where the part is in a bolted clamp stack | Low stress. PLA creeps under bolt clamp and lets the stack loosen. PA12 creeps too, so re-torque after the first runs. |
| Housing: containment band | Stacked laser-cut 1/8 in aluminum rings, about 15 mm radial wall | n/a | Any plastic as the only barrier | With the shroud the wheel drag drops, so an unloaded runaway reaches about 15,300 rpm (nominal windage) to 19,700 rpm (low). Those are at or past the PA6-CF burst estimate. The aluminum band is the containment; the plastic parts sit inside it. |
| Housing: shroud and side covers | PA6-CF | PLA | n/a | The shroud stays 1 to 2 mm from the bucket tips, so measure the printed wheel first. The cold exhaust (jet static temperature about 185 K) makes PLA brittle, and the shroud gets hit by exhaust, so PA6-CF is the better choice now that it is on hand. Leave the sides open or ducted for the exhaust. |
| Nozzle bracket | 1/8 in aluminum | PPA-CF FDM | PLA | Jet reaction is 18.6 N at the start. Aluminum is stiffer and holds the jet on the splitter. |
| Jigs (alignment gauge, balancing stand, drill guides) | PLA | n/a | n/a | Quick and cheap. |

## Printing the PA6-CF wheel on the H2S

The wheel is 217.5 mm over the bucket tips. It fits the H2S bed (about 340 x 320 mm, from memory, so confirm it) with about 100 mm to spare, and the heated chamber helps against nylon warping. It would also fit the X1C at 85 % of the bed, with more warping risk.

Print the wheel flat so the hoop stress and the bucket root pull lie in the strong XY plane. Dry the PA6-CF before printing (about 80 C for 8 to 12 h) and keep the wheel sealed with desiccant afterwards. Wet PA6 loses about a third of its strength in this database (conditioned factor 0.65) and grows slightly.

The bucket cups are the problem. Printed flat, the top of each half-cup is a dome over a cavity, so both half-cups need supports, and the support scars land in the cups where the surface matters most. There are two ways round it:

1. Print flat with tree supports, using the support material for PA as the interface if the AMS can feed it, then sand the cups.
2. Split the wheel at the splitter plane into two half-wheels, 14 mm thick each. Print each half outer face down: each half-cup is then an open bowl with no supports. Bolt the halves together through the disc with two dowel pins for alignment. The joint runs along the splitter crest, so sand it to a clean edge after assembly.

Option 2 gives the best cup surface. Option 1 keeps the splitter in one piece. Balance the wheel either way: FDM infill and walls vary in density.

## Where PPA-CF fits

PPA-CF is likely the most heat- and moisture-stable FDM option on hand, with by far the highest in-plane strength and stiffness (168 MPa, 11.8 GPa, from excerpts of the TDS). It is the right material for the pulley and for a backup wheel. It is also brittle: about 3 % elongation in XY and under 1 % in Z, so a crack or a burst gives sharp fragments with no warning. Because the TDS specimens were not annealed, the data do not depend on annealing. The 0.85 moisture factors in the database are guesses, and no water absorption or 1.8 MPa HDT value was found. Dry it at 100 to 140 C for 8 to 12 h in an oven (store page); the printer bed drying route is less effective.

## The SLS batch for the 9 pm slot

It is one slot, and with SLS the build height sets most of the time and powder used. Small parts packed into the gaps around the wheels cost almost nothing, so fill them. Typical SLS jobs run many hours plus a cool-down about as long again, so expect the parts the next day, not the same night. Plan the FDM work around that.

1. Wheel A, for competition.
2. Wheel B, a spare from the same build. Use it for the first spin test, so wheel A is only spun after B has shown the design holds.
3. Two or three bucket pairs on a rim-ring segment (`cad/pelton_bucket_pair.step`). Use one for sanding and sealing trials before touching the wheel. Use one for a static pull test of the bucket root: the centrifugal pull at 8,261 rpm is about 150 N per bucket, so hang three times that, about 450 N, from one bucket.
4. Two nozzle body blanks with the throat printed at 4.5 mm (to be reamed to 5.0) and the port printed at the 7/16 in tap-drill size (11.1 mm).
5. Test coupons: three tensile bars printed flat and three printed upright (ISO 527 1A or ASTM D638 type IV), if anyone can pull them. Otherwise a few 4 x 10 x 80 mm bars to snap by hand to compare flat and upright.
6. Hub spacers and sleeves, and a PA12 copy of the pulley as a backup.
7. A small leak-test cup: a closed cylinder with the same wall thickness as the nozzle body and a 1/4 NPT port, to check whether the wall holds air before trusting the nozzle blank.

## SLS issues and how to handle them

The figures in this section are typical ranges for SLS and MJF PA12, not measured on this printer.

Dimensional tolerance is about +/-0.3 mm or +/-0.3 % of the size, whichever is larger. On the 217.5 mm tip diameter that is up to about +/-0.65 mm, which eats much of a 1 to 2 mm shroud gap, so measure the wheel before printing the shroud. On the 5.0 mm throat, +/-0.3 mm changes the area by roughly -12 % to +12 %, about the difference between the 4.5 and 5.0 mm throats in the simulation. So print the throat undersize and drill or ream it to 5.0 mm.

The 2 mm bucket walls can come out 0.3 mm thick, and the buckets 10 to 15 % heavier. At 2.2 g per bucket the ring margin drops from +9 % to +4 %, and at 2.4 g it is gone. Weigh the wheel: the model's printed mass is about 248 g in MJF PA12. Compare against CAD volume times density and recheck the ring if the wheel is more than about 10 % over.

SLS PA12 is slightly porous. Walls under a few millimetres can weep air at 225 psig. The nozzle has a 1.0 mm wall at the exit lip and about 1.6 mm around the throat. Seal it by wicking thin cyanoacrylate into the bore and outer surface, or brushing on a thin epoxy, then leak-test under water at full pressure behind a shield. Dyeing colors the part but does not seal it.

A tapped 1/4 NPT thread in PA12 works for a few assemblies. The taper wedges the body open as it tightens, so stop at hand-tight plus one to two turns with PTFE tape, and expect the threads to wear. A brass hex nipple bonded into a plain printed socket is more robust if the printed body becomes the main nozzle.

Powder removal is easy for these parts: the nozzle bore and the bucket cups are open. Blow out the notch and the cup roots and check that no packed powder is left, since it would add unbalance.

The minimum reliable wall is about 0.8 to 1 mm. The 1.0 mm nozzle lip is at that limit, and the splitter ridge will not come out as a knife edge (expect a rounded ridge of a few tenths of a millimetre). File or sand the splitter to a sharp, centred edge after printing.

Large flat SLS parts warp little, but a thin disc can curl. The 6 mm disc carries the rim, so it should be fine. Check flatness and run-out on the rod before balancing.

As-printed surfaces are rough, with Ra of roughly 6 to 10 um. Bead blasting and sanding the cups improve it. A thin coat in the cups improves it further but adds mass unevenly, so do it before balancing.

## Post-processing steps

1. Depowder and bead blast or brush. Check the cups, notches and nozzle bore.
2. Measure tip diameter, bucket wall, disc flatness, and weigh the wheel.
3. Drill or ream the nozzle throat from 4.5 to 5.0 mm on the drill press, chamfer the inlet lightly and check with a 5.0 mm pin. Tap the port 1/4 NPT.
4. Seal the nozzle with thin CA or epoxy and leak-test it.
5. Sand the cups (for example 240, 400, 600 grit) and file the splitter sharp. Optionally coat the cups.
6. Dye black if wanted (cosmetic only).
7. Balance statically on the 608s on the rod. ISO G6.3 at 8,261 rpm allows about 0.019 g at the rim. Remove material on the back of the rim, not in the cups.
8. Spin-test wheel B first, behind the band, with the load connected and people out of the plane of the wheel.

## Runaway and containment

A belt break or open-circuit generator unloads the wheel. The simulator gives about 8,700, 12,400 and 16,900 rpm runaway for high, nominal and low windage. The PA12 wheel is estimated to burst at 14,900 to 15,600 rpm, so a low-windage runaway can burst it. At burst the wheel holds about 1.9 kJ, which the rough containment rule turns into about 8.6 mm of 6061 or 7.2 mm of mild steel. The stacked laser-cut rings in the build list (about 15 mm radial) cover that, as a minimum. A dump resistor across the generator and a fast shutoff valve on the air prevent the runaway in the first place.

A PPA-CF wheel would survive even the low-windage runaway by this estimate (strength / stress 1.7 at 16,900 rpm), but it stores about 3.0 kJ at that speed and, being brittle, would break into sharp pieces if a flaw let go. It does not remove the need for the band.

## Cold exhaust

The jet's static temperature is about 185 K (-88 C) at the start of the run. The bucket surfaces and the shroud face get cold during a 30 s run, though the bulk of the parts stays warmer because plastic conducts heat poorly. PA12 keeps its toughness at low temperature better than PLA. PPA-CF is brittle at any temperature. Frost can form on cold parts after the run; PA12 picks up little water from it.

## Moisture

Typical equilibrium water content at 50 % RH is around 0.5 to 1 % for PA12 and 2.5 to 3.5 % for PA6 (handbook-typical, not from a datasheet). This is why the database applies a 0.90 conditioned factor to PA12 and 0.65 to PA6-CF. Conditioned PA6-CF ends up with a burst estimate close to PA12 (16,200 against 14,900 rpm). PA12 parts need no drying before use.

## What to verify

- Which PA12 the SLS printer uses, and its datasheet. The database has HP MJF PA12 and EOS PA 2200, both from datasheet excerpts and not verified.
- The SLS build volume against a 217.5 mm x 28 mm wheel.
- Bambu PPA-CF (`bambu_ppa_cf`): tensile 168 / 57 MPa, modulus 11,800 / 4,300 MPa (XY / Z), elongation 3.2 / 0.9 %, density 1,250 kg/m3, HDT 227 C at 0.45 MPa, oven drying 100 to 140 C for 8 to 12 h. These come from search excerpts of a third-party copy of the TDS V1.0 and the Bambu store pages (`evidence = "tds-excerpt"`, `verified = false`). Poisson's ratio, service temperature and the moisture factors are guesses.
- The moisture factors for every nylon. They are typical figures for the base polymers.
- The bucket pull test and the tensile or snap coupons from the batch, as a check on the PA12 strength assumed (48 MPa x 0.85 process factor).
- The printed wheel mass and tip diameter.
