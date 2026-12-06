# Bolt-on buckets on an aluminum disc

The one-piece printed wheel takes too long to print. This note checks individually printed buckets fastened to laser-cut 1/8 in (3.175 mm) aluminum plate. The numbers come from `hackallax/bucket_mount.py` (run `python -m hackallax.bucket_mount`). The CAD for the recommended joint is in `hackallax/cadgen/bucket_mount.py`, which writes `cad/bolt_on_bucket.step`, `cad/bucket_plate.dxf` and `cad/bolt_on_bucket.png`.

## Answers

Will PLA buckets survive? At the 8,700 rpm design speed, yes, but with a thin margin and only in the sandwich joint below. The weakest point is the cup-to-tab neck, with a safety factor of about 2.8 against the knocked-down strength (the target is 3), and jet fatigue at the neck is at 3.0. PLA buckets separate at about 17,700 rpm. That is above the nominal-windage runaway (15,300 rpm, where the safety factor is only 1.3) but below the low-windage runaway (19,500 rpm). PLA also relaxes any bolt clamp within days, softens near 55 C, and is brittle. Use PLA for fit checks and the first low-pressure spins only.

Which material? PA6-CF printed with the tab flat on the bed. In the sandwich joint it has a safety factor of about 5 at 8,700 rpm and separates at about 25,400 rpm moisture-conditioned (about 32,000 rpm dry). That clears the 19,500 rpm runaway with a safety factor of about 1.6. PPA-CF is stronger again (separation about 35,000 rpm) but brittle. SLS PA12 separates at about 23,000 rpm and is the backup, as before. The bolt-on wheel tolerates a runaway better than the one-piece PA6-CF wheel (burst estimate about 16,200 rpm), because the aluminum now carries the hoop load and each bucket only has to hold itself.

Which attachment? Clamp the tab between two plates with two M4 bolts in line radially (layout f). It beats every single-plate layout because it is symmetric. With the tab on one face of a single plate, the centrifugal pull acts 3 mm off the shear plane. That bends the tab and pries the bolts, and the tab net section then fails first in every lapped layout. Two bolts radial on one plate (a) is the worst of all. Side-by-side (b), splayed-back (c) and triangle (d) layouts are each about 25% better than (a), but still well short of the sandwich. Splaying the bolts back toward the trailing side gains nothing worth having: the jet force (13 N) is small next to the centrifugal pull (240 N), so the bolt pattern only has to resist the radial load. A third bolt adds mass and holes without fixing the eccentricity. A dovetail in a two-plate slot (e) is the lightest option and needs no bolts, but it separates earlier than the sandwich (about 20,600 rpm in PA6-CF). It also needs a tight laser-cut fit and some other way to stop the buckets sliding out axially.

## Loads

| Item | Value | Note |
| --- | --- | --- |
| Jet force, stalled | 17.1 N | mdot (c - U)(1 + k cos beta), 28 g/s, 411 m/s, k 0.5, beta 15 deg |
| Jet force at 8,700 rpm | 13.3 N | U = 91 m/s; once per revolution |
| Jet cycles per bucket, 20 runs of 30 s | 87,000 at 8,700 rpm | up to 195,000 if every run were a 19,500 rpm runaway |
| Bucket mass, 6 mm tab, M4 holes | PA6-CF 3.34 g, PLA 3.80 g, PPA-CF 3.83 g, PA12 3.09 g | CadQuery volume 3.06 cm³; cup alone 1.34 cm³ |
| Centre of mass | r 86.0 mm, 4.1 mm behind the cup opening plane | the bolt line is put on it, so centrifugal load adds no moment |
| Centrifugal pull, PA6-CF | 238 N at 8,700, 737 N at 15,300, 1,198 N at 19,500 rpm | m r w² |
| Centrifugal pull, PLA | 271 N at 8,700, 1,362 N at 19,500 rpm | |

The jet acts at the pitch radius, 23 mm above the bolt group centroid, so it adds an in-plane moment of about 0.3 N m. The bolts share it as a shear couple.

## Layout comparison

M4 bolts (class 4.6 assumed), 6 mm tab, 6061-T6 plate, nylons moisture-conditioned, 8,700 rpm. SF is the smallest ratio of knocked-down strength to stress over all speed-dependent checks. "Separates" is the speed where that ratio reaches 1. Bolt shear and tension are the worst bolt.

PA6-CF:

| Layout | Bucket | Bolt shear | Bolt tension | Weakest check | SF at 8,700 | Separates |
| --- | --- | --- | --- | --- | --- | --- |
| a) 2 bolts radial, one plate | 3.34 g | 125 N | 44 N | tab net section + lap bending | 2.2 | 13,000 rpm |
| b) 2 bolts tangential, one plate | 4.09 g | 172 N | 67 N | tab net section + lap bending | 3.6 | 16,600 rpm |
| c) 2 bolts splayed back 35 deg, one plate | 4.43 g | 172 N | 57 N | tab net section + lap bending | 4.0 | 17,400 rpm |
| d) 3 bolts triangle, one plate | 5.30 g | 135 N | 44 N | tab net section + lap bending | 3.6 | 16,600 rpm |
| e) dovetail in a 2-plate slot | 2.17 g | none | none | plastic dovetail ears in shear | 4.9 | 20,600 rpm |
| f) 2 bolts radial, between 2 plates | 3.34 g | 125 N | 0 | cup-to-tab neck, Kt 1.9 | 5.1 | 25,400 rpm |

Separation speed for the other materials:

| Layout | PLA | PA6-CF | PPA-CF | SLS PA12 |
| --- | --- | --- | --- | --- |
| a) radial, one plate | 9,400 | 13,000 | 17,800 | 12,000 |
| b) tangential, one plate | 11,900 | 16,600 | 22,700 | 15,300 |
| c) splayed back, one plate | 12,500 | 17,400 | 22,500 | 16,000 |
| d) triangle, one plate | 11,900 | 16,600 | 22,700 | 15,300 |
| e) dovetail | 14,600 | 20,600 | 28,400 | 18,900 |
| f) sandwich | 17,700 | 25,400 | 35,400 | 23,300 |

The single-plate rows assume through bolts and nuts. Heat-set inserts in the tab would see at most 77 N of prying tension, against a typical pull-out of about 1,200 N for an M4 insert (hobby test data, not verified), so insert pull-out is never the limit. The lap bending in the tab is.

## The recommended joint in detail

Sandwich, PA6-CF, M4, at 8,700 rpm (`check(MountDesign(), "bambu_pa6_cf")`):

| Check | Stress | Strength | SF |
| --- | --- | --- | --- |
| Cup shell at the neck top, Kt 2 | 1.6 MPa | 46 MPa | 29 |
| Cup-to-tab neck, fillet r 3, Kt 1.9 | 9.2 MPa | 46 MPa | 5.1 |
| Neck fatigue, Goodman, Se = 0.3 S | 2.1 MPa | 14 MPa | 6.6 |
| Bolt shear (double shear) | 12 MPa | 240 MPa | 20 |
| Bolt bearing on the 6 mm tab | 5.2 MPa | 46 MPa | 8.9 |
| Bolt bearing on the 3.175 mm aluminum | 4.9 MPa | 414 MPa | 84 |
| Shear-out of the tab | 1.4 MPa | 26 MPa | 18 |
| Shear-out of the aluminum edge (9 mm) | 1.3 MPa | 186 MPa | 139 |
| Tab net section at the outer bolt | 5.2 MPa | 46 MPa | 8.9 |
| Washer pressure at 0.3 N m (creep) | 3.8 MPa | 14 MPa | 3.6 |

At 19,500 rpm the neck SF drops to 1.6, the tab net section to 1.8 and bearing on the tab to 1.9. The aluminum is never close. The same joint in PLA has SF 2.8 at the neck, 3.0 in neck fatigue and 4.6 on the net section at 8,700 rpm. At 15,300 rpm the neck is at 1.3 and bearing and net section at 1.5. At 19,500 rpm the neck, bearing and net section are all below 1.

The neck is where the cup meets the tab. It can only be 7.5 mm wide tangentially, because the cup back is 9 mm deep, so the fillet radius matters. Kt is about 1.9 with r 3 and about 3 with a sharp corner, which costs roughly a third of the separation speed. A metal sleeve through the tab (compression limiter) stops clamp creep, but with a 10 mm wide tab the larger hole weakens the net section more than it helps. Use plain holes and a light clamp.

Printing the tab standing up, so the centrifugal load crosses the layers, drops PA6-CF separation from 25,400 to 16,500 rpm and PPA-CF from 35,400 to 19,900 rpm. PLA hardly changes (17,700 to 16,600) because its Z strength is close to its XY strength.

M3 or M5 bolts change little, because the neck sets the limit. With M3, PA6-CF separates at 23,300 rpm; with M5 it separates at 22,900 rpm, and the wider tab adds 0.4 g. M4 is the middle choice.

## Aluminum disc

Two plates, 178 mm OD, 30 mm bore, 48 holes of 4.4 mm at r 80 and r 69, four hub holes. The rotating-disc (Lamé) stresses below take the 24 bucket pulls as a uniform tension at the plate edge, with Kt 3 at the holes (peak = 3 sigma_theta - sigma_r).

| | 8,700 rpm | 15,300 rpm | 19,500 rpm |
| --- | --- | --- | --- |
| Peak at the outer bucket holes | 21 MPa | 64 MPa | 103 MPa |
| Hoop stress at the bore | 23 MPa | 72 MPa | 117 MPa |
| Peak at hub holes on r 22 | 45 MPa | 139 MPa | 226 MPa |
| SF on yield at the bucket holes, 6061-T6 (276 MPa) | 13 | 4.3 | 2.7 |
| SF on yield at the bucket holes, 5052-H32 (193 MPa) | 9.4 | 3.0 | 1.9 |

The plate is fine at the design speed in either alloy. In a 19,500 rpm runaway the hub holes would yield locally in 5052-H32 and are near yield in 6061-T6. Local yielding at a hole in ductile aluminum is not a burst, but check the plates after any runaway, and move the hub bolts outward if the hub allows. Lightening holes are left out. Eight 26 mm holes on r 45 would leave ligaments carrying several times the solid-disc hoop stress, and would gain only about 3 W of 30 s average.

The disc slot for option e (in `MountDesign`): 7 mm wide at the rim, opening to a 13 mm head 3 mm below it, flanks at 45 deg, 7 mm deep, cut through two plates. The aluminum lugs between slots are about 9 mm wide and run at SF 3.4 (6061-T6) at 19,500 rpm. A laser kerf of 0.1 to 0.2 mm and printing tolerance make a tight fit hard. A loose dovetail rattles once per revolution under the jet.

Mass and inertia, PA6-CF buckets:

| Part | Mass | Inertia |
| --- | --- | --- |
| Two solid plates | 415 g | 1.69 g m² |
| 48 M4 bolt sets (about 3 g each) | 144 g | 0.80 g m² |
| 24 buckets | 80 g | 0.59 g m² |
| Bolt-on wheel total | about 680 g with the hub | 3.08 g m² |
| One-piece printed wheel (`structures.mass_properties`) | 310 g | 1.61 g m² |

Twice the inertia slows spin-up but costs little score. In `simulate` with the baseline (16/96 gears, 10 ohm, nominal windage, shroud), the extra inertia gives 474 W average and 726 W best 1 s, against 485 W and 731 W. 90% speed is reached at 3.2 s instead of 1.7 s. M3 bolts would save about 75 g and 0.4 g m².

## Bucket as a projectile and containment

A released bucket leaves at the speed of its centre of mass (r 86 mm, a little inside the pitch radius because of the tab).

| Speed | PA6-CF bucket, 3.34 g | PLA bucket, 3.80 g | 6061 band to stop one bucket (rough) |
| --- | --- | --- | --- |
| 8,700 rpm | 78 m/s, 10 J | 78 m/s, 12 J | 1.4 mm |
| 15,300 rpm | 138 m/s, 32 J | 138 m/s, 36 J | 2.5 mm |
| 19,500 rpm | 176 m/s, 52 J | 176 m/s, 59 J | 3.1 mm |

The band thickness is the larger of the shear-plug and band-stretch rules in `structures` (18 x 10 mm contact patch, 40 mm wide band at r 112). These are rough rules, not a rating. A 1/8 in aluminum band is marginal for a single bucket at 19,500 rpm. Use two layers or a steel band, and keep people out of the plane of the wheel during every run. A loose bucket also unbalances the wheel violently, so expect it to hit the shroud and the nozzle on its way out.

## Balance

ISO G6.3 at 8,700 rpm for a 0.68 kg rotor allows 4.7 g mm, or 0.047 g at r 100 mm. Printed buckets typically vary by a few hundredths of a gram. With a 0.03 g scatter in random order, 24 buckets leave about 0.24 g of unbalance, five times the allowance. Weighing to 0.01 g and putting the heaviest opposite the next heaviest (`sorted_pair_imbalance`) brings that to about 0.04 g, within the allowance. Weigh each bucket with its bolt set if the bolts vary.

## Recommendation

- Buckets in PA6-CF (dried, printed from a dry box, annealed 80 C 12 h like the TDS specimens). PPA-CF if you want more margin and can live with brittleness. SLS PA12 as the backup. PLA only for fit checks and gentle spins.
- Sandwich joint: tab 6 mm thick and 10 mm wide, clamped between two 1/8 in plates. Two M4 bolts in line radially at r 80 and r 69, 9 mm from the plate edge and 9 mm from the tab end. Bolt line on the bucket's tangential centre of mass.
- Fillet the cup-to-tab neck at r 3 or more on both sides. It is the weakest point of the bucket.
- Two plates. A third plate adds 210 g and 0.85 g m² and the plates are nowhere near their limit.
- Assembly: washers on both sides, nyloc nuts (or medium thread locker on plain nuts), snug only, about 0.3 N m for M4. The joint carries load by bolt bearing, not friction. A higher clamp creeps out of the plastic anyway: at 1 N m on PLA the washer pressure is 13 MPa, well above the about 4 MPa PLA tolerates for weeks. Check and re-snug the nuts before each test day. Put spacers between the plates at the hub, the same thickness as the tabs.
- Weigh and sort the buckets as above. Spin the assembled wheel by hand and check it runs true before air goes on.
- Print each bucket with the tab flat on the bed, so the centrifugal pull runs along the layers. The cup lobes then need supports under one side. Sand the cup afterwards, since the layer lines cross the flow. Each bucket is about 3 cm³ of plastic, so 24 buckets are about 73 cm³, roughly a third of the plastic in the one-piece wheel. A bed of 24 should print in well under a day on the H2S (a guess from volume, not a slicer estimate), and a failed bucket costs one bucket, not a wheel.

## Assumptions to check

- The strength factors are typical values or guesses, not datasheet numbers. They are bearing strength = knocked-down tensile strength, in-plane shear = 0.55 x tensile, fatigue strength = 0.25 (PLA) to 0.30 (nylons) x tensile at about 1e5 cycles, and long-term creep stress = 0.15 (PLA) to 0.35 (PPA-CF) x tensile. Material values come from `data/materials.toml` and are unverified.
- The neck Kt comes from a rough Peterson-like fit, and the cup shell Kt of 2 is a guess. The neck is the limit for the recommended joint, so a printed bucket pulled to failure, or a spin test to 12,000 rpm behind the band, is worth more than further refinement.
- The bolts are assumed property class 4.6, the weakest likely grade. They are not the limit.
- The plate alloy is unknown. 5052-H32 is fine at the design speed and yields locally at the hub holes in a full runaway.
- The bolt set mass (3 g for M4) is rough.
