> The drive is now spur gears. The largest bearing load is the tooth force, about 53 to 60 N at peak power, not the 110 to 230 N belt load used below, so the bearing friction and life figures here are on the safe side.

# 608-2RS bearings for the wheel shaft

Analysis for the "SHKI 20 Pcs 608 2RS" pack (generic 608-2RS: 8 mm bore, 22 mm OD, 7 mm wide,
rubber contact seals both sides, pre-greased, unknown precision grade). Numbers come from
`hackallax/bearings.py`; run `python3 -m hackallax.bearings` to regenerate them.

## Verdict

The 608 is a good bearing for this wheel shaft, but not as delivered. Load capacity, life and
speed rating are all comfortable for the normal run. The two rubber contact seals cost about
25 W at 10,000 rpm for the pair (range 17 to 50 W for cheap bearings), which is 1.5 to 3 % of
the wheel's ~1.5 kW and more than everything else in the bearing combined. Pull the seals, wash
out the grease and run them lightly oiled, and the pair drops to 3 to 6 W at 10,000 rpm.

Even sealed and greased they beat the oiled bronze bushing in the notes at running speed
(45 W for two bushings at 10,000 rpm, rising with the square of speed).

Contact seals are the one real speed limit: a 2RS is rated to about 22,000 rpm, and a runaway
(belt or load lost) on a 200 mm wheel can pass 30,000 rpm. Open or shielded 608s are rated to
38,000 to 48,000 rpm.

## Catalogue data used

SKF 608 family, typical values. The SKF and distributor pages could not be fetched from the
session that did this work, so the dataclass carries `verified = False`. C, C0 and the 22,000 /
48,000 rpm limiting speeds match RS Components listings seen in web search results. The rest
is from the SKF catalogue as remembered, and should be checked on skf.com before anyone quotes it.

| Item | Value |
|---|---|
| d x D x B | 8 x 22 x 7 mm, dm = 15 mm |
| Dynamic load rating C | 3.45 kN |
| Static load rating C0 | 1.37 kN |
| Fatigue load limit Pu | 57 N |
| Reference speed (open, 2Z) | 75,000 rpm |
| Limiting speed, open | 48,000 rpm |
| Limiting speed, 2Z shields / 2RSL low-friction seals | 38,000 rpm |
| Limiting speed, 2RSH contact seals | 22,000 rpm |
| Mass | 12 g |

The SHKI bearing has no published ratings. Generic chrome-steel 608s are usually close on C and
C0. Where they differ is precision, seal lip pressure and how much grease is packed in, and those
are what drive the losses.

## Loads assumed

At 10,000 rpm and 1.75 kW:

- Jet on the buckets, 16 N tangential at U = 100 m/s (21 N at stall).
- Wheel weight, 3 N (0.3 kg).
- Belt shaft load, 177 N. Small pulley on the wheel shaft (HTD 5M 16T, 25.5 mm pitch), 4:1 to a
  102 mm pulley, 150 mm centres, effective pull Fe = 2T/d = 131 N, shaft load = 1.4 Fe sin(wrap/2).
  A V-belt needs roughly 2.2 Fe, about 230 N. The tension is set once for peak torque and does not
  fall through the run, so the shaft load stays about the same.
- Imbalance, m e w^2. 1 g at 100 mm is 110 N at 10,000 rpm and 990 N at 30,000 rpm. A 0.3 kg
  wheel balanced to G6.3 gives only 2 N at 10,000 rpm.

Bearing reactions for the default layout (wheel overhung 25 mm outboard of bearing A, bearings
40 mm apart, pulley 15 mm outboard of bearing B, belt pulling the same way as the jet):
A 41 N, B 234 N. The belt, not the wheel, loads the shaft. Moving the wheel between the bearings
changes little. Putting the pulley between the bearings, or close to one of them, matters more.
`WheelShaft` and `shaft_reactions` take the positions as inputs.

## Losses by lubrication case

Two bearings, 41 N and 234 N radial, no axial load, 30 C, SKF friction model. Watts.

| Case | 3,000 | 6,000 | 10,000 | 14,000 | 20,000 rpm |
|---|---|---|---|---|---|
| a. 2RS as delivered, two seals, grease | 7.9 | 15.9 | 25.5 | 34.3 | 46.6 |
| a1. one seal removed, grease | 4.9 | 9.8 | 15.4 | 20.1 | 26.4 |
| b. seals removed or 2Z, grease | 1.8 | 3.8 | 5.3 | 6.0 | 6.2 |
| c. seals removed, washed, ISO VG 22 oil | 1.2 | 2.9 | 5.7 | 8.8 | 13.6 |
| d. open, flushed, nearly dry VG 10 film | 1.0 | 1.8 | 3.1 | 4.7 | 7.2 |
| Bronze bushings x2, Petroff, VG 22 | 4.0 | 16.1 | 44.6 | 87.5 | 178.5 |

Spread for cheap bearings at 10,000 rpm (low / nominal / high, W): case a 17 / 25 / 50,
case a1 11 / 15 / 30, case b 5 / 5 / 10, case d 3 / 3 / 4. The high end assumes seal lips twice
as tight as SKF's RSH, a heavier base oil, and fresh, overpacked grease churning at three times
the run-in rolling friction. Cheap 608-2RS are often like that when new.

Notes on the numbers:

- In case a the seals are about 80 % of the loss. SKF's seal term is a constant torque, about
  9.6 N mm per bearing, so the seal loss rises in proportion to speed.
- The SKF model's grease starvation factor makes case b level off above 10,000 rpm. A freshly
  packed open bearing will be worse than the table until the grease has been pushed aside,
  which takes a few minutes of running.
- Palmgren, with the same seal term added, comes within about 25 % of SKF for VG 22 oil
  (case c) and about 40 % lower for the nearly dry case d. For an open greased bearing
  (case b) it gives about three times the SKF value at 10,000 rpm (17 W against 5 W), because
  it has no starvation term. Both models are in the module.
- Light axial preload adds to the loss. In case c at 10,000 rpm the pair goes from 5.7 W with
  no preload to 7.1 W at 5 N, 9.1 W at 20 N and 11.6 W at 50 N.
- Over a 30 s run (9,600 to 3,100 rpm) the two sealed bearings dissipate about 450 J. With the
  seals out and oil in, it is about 85 J.

## Speed check

| Speed | n dm (mm/min) | Seal lip speed | Fraction of limit, 2RS / 2Z / open |
|---|---|---|---|
| 10,000 | 150,000 | 6.3 m/s | 0.45 / 0.26 / 0.21 |
| 14,000 | 210,000 | 8.9 m/s | 0.64 / 0.37 / 0.29 |
| 17,000 | 255,000 | 10.8 m/s | 0.77 / 0.45 / 0.35 |
| 20,000 | 300,000 | 12.7 m/s | 0.91 / 0.53 / 0.42 |
| 30,000 | 450,000 | 19.0 m/s | 1.36 / 0.79 / 0.62 |
| 35,000 | 525,000 | 22.2 m/s | 1.59 / 0.92 / 0.73 |

Normal runs, including a 250 mm wheel or a higher load resistance (14,000 to 17,000 rpm), are
fine with any variant. A runaway is past the contact-seal rating and close to the 2Z rating.
It is a short event, and the wheel itself is the bigger problem at that speed (see the notes on
containment), but it is one more reason to run open bearings.

Seal heating over a run is modest. If none of the heat leaves the bearing and the 10 g of shaft
beside it during the 30 s, a sealed bearing warms about 22 K, and the lip contact band runs
perhaps 5 K above that. The oiled open bearing warms about 4 K. NBR lips are fine to around
100 C, so heating within one run is not a concern. Back-to-back runs at speed with no cooling
time would be, and the grease thins as it warms, which helps the loss a little.

## Life, static load and skidding

- L10 at bearing B (234 N) at 10,000 rpm is about 5,000 hours. Running time is not a concern.
- Static safety C0/P0 is about 6 at the belt load. In a runaway at 30,000 rpm with a 1 g at
  100 mm imbalance, the overhung wheel puts about 1,600 N on bearing A, so s0 = 0.85 and the
  raceways would brinell. Balance the wheel. That makes the shaft quieter and the bearings live.
- SKF minimum radial load, Frm = kr (nu n / 1000)^(2/3) (dm/100)^2 with kr = 0.025. With the
  factory grease at 30 C it is 84 N at 10,000 rpm and 134 N at 20,000 rpm. Bearing A carries
  about 40 N, so its balls can skid, which shows up as noise and smearing. With VG 22 oil the
  figure drops to 27 N at 10,000 rpm and 43 N at 20,000 rpm, and with VG 10 to 15 and 24 N.
  A light axial preload solves this for a deep-groove bearing.

## Recommendation

1. Use the 608s, not the bushings. Pick the best two of the 20 with the spin test below.
2. Remove both seals: lift the lip with a pin or scalpel at the outer edge. If dust is a worry,
   leave one seal on the outboard side (case a1, about half the seal loss). Buying 608-2Z or
   open 608s also works and gives a 38,000 to 48,000 rpm rating. Shields are a good choice if
   the bearings will see hours of test running.
3. Wash out the grease with isopropyl alcohol or naphtha. Spin the bearing dry in the solvent,
   blow it out, then add one or two drops of ISO VG 10 to 22 oil (sewing machine, spindle or
   instrument oil). That is case c to d. Re-oil before each test day. A dry bearing will last
   for 30 s runs and a few hours of testing, but not indefinitely.
4. Mounting: put the pulley as close to its bearing as the belt allows, since the belt is the
   largest load. Fix one bearing axially on both rings (locating) and let the other float in
   its housing bore, with a wave spring or a light compression spring on the floating outer
   ring. Aim for 10 to 20 N of preload. SKF's guideline for motors is 40 to 80 N, but at these
   loads that costs more friction than it saves. On a Turgo, take the 5 N jet thrust on the
   locating bearing. No thrust washer is needed.
5. Fits:
   - Shaft (rotating inner ring): 8 mm j5 or k5 (j5 is +0.004 / -0.002 mm, k5 is +0.007 / +0.001 mm).
     A ground 8 mm h6 rod is slightly loose. Use retaining compound (Loctite 638/641) on the
     locating bearing rather than chasing a press fit.
   - Housing: 22 mm H7 (0 / +0.021 mm), or J7 for the locating bearing. A printed nylon bore
     will not hold this. It creeps under the outer ring load, swells with moisture, and grows
     with heat. Use an aluminum bearing block or a reamed aluminum or brass sleeve pressed or
     bonded into the print. If the housing must be printed, print the bore 0.1 to 0.2 mm
     undersize and ream or press-size it, or heat-press the bearing in (heat the bearing, not
     the plastic, to about 80 C). Expect it to need re-tightening, and do not rely on it at
     runaway speed.
6. Keep the generator-side shafts in mind. Any idler or jackshaft on the slow side turns
   2,500 rpm or less. Sealed 608-2RS are fine there as delivered (about 7 W for a sealed pair
   at 2,500 rpm with belt load, about 1 W if oiled). Leave their seals in.

## Spin-down test

Measure the real drag of the bearings you have, and pick the best pair from the 20.

Pair test (the real configuration):

1. Mount the two bearings in their housing on the wheel shaft with the wheel and belt removed.
2. Fit a compact steel disc, for example 60 mm diameter and 20 mm thick (0.44 kg,
   I = 0.5 m r^2 = 2.0e-4 kg m^2). A small, thick disc keeps windage low: about 0.25 N mm at
   10,000 rpm, `disc_windage_torque`.
3. Spin it up with a drill on a rubber wheel or an air jet, release, and log speed against time.
   An optical tachometer with a reflective strip, or a Hall sensor and a magnet into a
   microcontroller, works. So does phone slow-motion video of a marked disc.
4. Fit the speed record with a polynomial and use T = -I dw/dt
   (`torque_from_spindown(t, rpm, I, disc_radius=0.03)`, which also subtracts the windage).
   Expected with this disc: sealed and greased, about 20 N mm for the pair at 10,000 rpm, so
   the disc stops from 10,000 rpm in about 10 s. Oiled open bearings are about 1 to 2 N mm and
   coast for minutes. For those, use a lighter disc, or just compare coast times.
5. Repeat at least three times. Report torque at 3,000 and 10,000 rpm.

Batch screen for single bearings: press each bearing onto a fixed 8 mm pin and push a small
ring of known inertia onto the outer ring (an O-ring friction fit is enough). Spin it by hand
or with an air blast, and time the coast from a set speed. Rank the 20 by coast time. Rough or
notchy bearings show up as short, uneven coasts. Do the screen after the seals are removed and
the bearings are cleaned and oiled, since that is how they will run.

## Least certain inputs

- The SKF seal constants (RSH: KS1 = 0.028, beta = 2.25, KS2 = 2 N mm, ds = d1 = 12.1 mm). The
  generic seal drag could easily be 0.5 to 2 times this. The spin test answers it directly.
- How much grease is in a generic bearing, its base oil, and how long it churns before settling.
- The belt shaft-load factor and the pulley position. These set the radial loads, but friction
  scales only with load^0.54, so the effect on loss is small.
- Behavior of a nearly dry bearing (case d uses an assumed 0.6 starvation factor on rolling
  friction).
- Catalogue values: none were read from skf.com directly (see above).
