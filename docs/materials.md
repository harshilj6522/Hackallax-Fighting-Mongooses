# Materials for the Hackallax wheel

This page summarizes `hackallax/data/materials.toml` and the checks in `hackallax/structures.py`.
Run `python3 -m hackallax.materials` for the full table and `python3 -m hackallax.structures`
for a rotor check at 10,000 rpm.

## Read this first: data status

None of the numbers below is marked `verified` yet. When the database was written, the
session's network blocked the Bambu Lab, Shopify CDN, HP and EOS hosts, so the TDS PDFs could
not be opened. The filament values came from web-search excerpts that quote the Bambu TDS
(or third-party copies of it). They are marked `evidence = "tds-excerpt"`. Metal and stock
plastic values are handbook-typical (`evidence = "typical"`). Before you rely on a number,
open the `source` link in the TOML, check it, and set `verified = true`.

Known discrepancies:

- PAHT-CF XY tensile: the Bambu TDS excerpt says 88 +/- 7 MPa; some retailer pages say 92 +/- 7. The database uses 88.
- PAHT-CF density was not found. 1060 kg/m3 is a guess for PA12-CF.
- Bambu PC: only a retailer listing was found. Z strength and modulus are guesses.
- H2D build area: 350 x 320 mm is the combined area of both nozzles. One nozzle reaches 325 x 320 mm, and the database uses that.

## Candidate wheel materials

Strengths are for printed ISO 527 coupons from the TDS. For the Bambu nylons the coupons
were annealed and dried at 80 C for 12 h before testing, so these are best-case dry values.

| Material | Process | Density kg/m3 | Tensile XY MPa | Tensile Z MPa | Modulus XY / Z MPa | Elong. XY % | HDT 0.45 / 1.8 MPa, C | Evidence | Source |
|---|---|---|---|---|---|---|---|---|---|
| Bambu PAHT-CF | FDM | 1060 (guess) | 88 | 64 | 3860 / 2180 | 10.4 | 194 / 170 | tds-excerpt | [TDS](https://cdn.shopify.com/s/files/1/0380/5149/files/Bambu_PAHT-CF_Technical_Data_Sheet.pdf) |
| Bambu PA6-CF | FDM | 1090 | 102 | 48 | 4430 / 2170 | n/a | 186 / 164 | tds-excerpt | [TDS copy](https://polyalkemi.no/wp-content/uploads/2024/01/Bambu_PA6-CF_Technical_Data_Sheet-v2.pdf) |
| Bambu PA6-GF | FDM | 1140 | 75 | 27 | 2850 / 1950 | 3.9 | 182 / n/a | tds-excerpt | [TDS copy](https://www.additive-x.com/shop/mpattachments/file/viewonline/id/886/product_id/2694) |
| Bambu PLA Basic | FDM | 1240 | 39 | 35 | 2580 / n/a | n/a | 57 / n/a | tds-excerpt | [TDS](https://cdn.shopify.com/s/files/1/0380/5149/files/Bambu_PLA_Basic_Technical_Data_Sheet.pdf) |
| Bambu PETG HF | FDM | 1280 | 34 | 23 | 1810 / 1540 | n/a | 69 / 62 | tds-excerpt | [TDS copy](https://device.report/m/786f742fa054b8cdfea6c523800949d26b5fa3639447ef2cc6199ea0b27ad72e.pdf) |
| Bambu PC | FDM | 1200 | 55 | 35 (guess) | 2100 / 1900 (guess) | 3.8 | 117 (load not stated) | tds-excerpt | [retailer](https://www.matterhackers.com/store/l/bambu-lab-pc-filament-175mm-1kg/sk/MW2UAM7T) |
| HP MJF PA12 | SLS/MJF | 1010 | 48 | 48 | 1700 / 1800 | 20 | 175 / 95 (unverified) | tds-excerpt | [datasheet copy](https://proto3000.com/wp-content/uploads/2021/07/Proto3000_HP-PA12-material-datasheet-1.pdf) |
| EOS PA 2200 | SLS | 930 | 48 | 42 (guess) | 1700 / 1600 | 18 | n/a | tds-excerpt | [EOS MDS](https://www.eos.info/polymer-solutions/polymer-materials/data-sheets/mds-pa-2200) |

Moisture: nylon absorbs water from room air and loses strength and stiffness. The database
uses these assumed knockdowns from dry to conditioned (about 50 % RH): PA6-CF and PA6-GF 0.65
strength / 0.55 modulus, PAHT-CF 0.85 / 0.80, PA12 0.90 / 0.85, PC 0.95, PLA and PETG 1.0.
These are typical figures for the base polymers, not TDS values.

## How the allowable is built

    allowable = TDS strength (XY or Z) x moisture factor x process factor / safety factor

The process factor covers the gap between an ideal coupon and a real part with seams,
voids and sharp corners at the bucket roots: FDM 0.70, SLS 0.85, machined stock 1.0. This is
an assumption. The default safety factor is 3 because the part spins at 100 m/s next to people.

## Allowable rim speed

For a bare thin rim the hoop stress is rho U^2, so U_max = sqrt(allowable / rho). This does not
depend on wheel diameter. Values below are at safety factor 3, XY direction. The rpm column is
for a 200 mm pitch diameter.

| Material | Allowable dry MPa | Allowable conditioned MPa | U_max conditioned m/s | rpm at 200 mm |
|---|---|---|---|---|
| Bambu PAHT-CF | 20.5 | 17.5 | 128 | 12,250 |
| Bambu PA6-CF | 23.8 | 15.5 | 119 | 11,380 |
| Bambu PA6-GF | 17.5 | 11.4 | 100 | 9,540 |
| Bambu PC | 12.8 | 12.2 | 101 | 9,630 |
| HP MJF PA12 | 13.6 | 12.2 | 110 | 10,510 |
| EOS PA 2200 | 13.6 | 12.2 | 115 | 10,960 |
| Bambu PLA Basic | 9.1 | 9.1 | 86 | 8,180 |
| Bambu PETG HF | 7.9 | 7.9 | 79 | 7,520 |

The buckets make this worse. A rim ring that carries 30 buckets of 2 g behaves as if its
density were about twice the plastic's (`ring_effective_density`). With the default geometry in
`RotorDesign` (ring 8 x 14 mm), PAHT-CF at 10,000 rpm gives 18.8 MPa in the ring against a
17.5 MPa conditioned allowable: a warning, not a failure. A slightly larger ring section, lighter
buckets, or a dry wheel clears it. The estimated burst speed for that design is about 16,700 rpm.

## Recommended wheel material

Print the wheel in Bambu PAHT-CF on the X1C. Reasons:

1. It has the best conditioned strength-to-density ratio of the printable options, so the highest allowable rim speed.
2. Its Z strength (64 MPa) is much closer to XY than PA6-CF (48) or PA6-GF (27), so bucket features that end up loaded across layers are less of a weak point.
3. It is PA12-based, so it takes up less water than PA6 and its properties drift less between test day and competition day.
4. It is stiff (3.9 GPa), which keeps the buckets from flexing under the jet.

PA6-CF is stronger when bone dry but loses more when it absorbs water. Use it only if parts are
dried right before the run and stored sealed. PA6-GF is weak across layers. PLA and PETG are
fine for fit checks and a low-speed mock-up, not for the competition wheel. An outsourced MJF
PA12 wheel is a good backup: nearly isotropic and consistent, but weaker than PAHT-CF.

## Print orientation

Print the wheel flat on the bed. Hoop and radial stresses and the bucket root bending all lie
in the XY plane, which is the strong direction. Keep bucket roots blended into the rim with
generous fillets, and avoid seams at the bucket roots (set the seam position to the back of the
part or use a scarf seam). Use high wall count (4 to 6) and 100 % infill in the disc and rim;
the hoop load runs along the perimeters, which is where FDM is strongest.

A 224 mm wheel uses 88 % of the 256 mm X1C bed. Above about 90 % nylon tends to lift at the
edges; `bed_fit()` warns above that. A 250 mm wheel needs the H2D (325 x 320 mm single nozzle).

## Drying, storage and annealing

- Dry PAHT-CF at 80 C for 8 to 12 h before printing (the store page says 8 h; the TDS coupons were dried 12 h). Print from a dry box.
- PA6-CF and PA6-GF: 80 C for 10 to 12 h. They are more moisture sensitive than PAHT-CF.
- All carbon and glass filled filaments need a hardened steel nozzle. The X1C ships with one; the P1S, P1P and A1 do not.
- Use an enclosed printer for nylon. The P1P and A1 are open and not a good choice.
- Anneal finished nylon parts the way the TDS coupons were treated: 80 C for 12 h. The TDS gives no other annealing schedule.
- Store finished wheels sealed with desiccant. Run the `conditioned` checks unless you dry the wheel shortly before the run.

## Metal and stock parts

| Part | Material | Why |
|---|---|---|
| Nozzle | C360 brass (6061-T6 is acceptable) | Machines cleanly at a 3.5 mm throat, resists erosion better than aluminum |
| Hub | 6061-T6 | Light, easy to machine; bolt the printed wheel to a flange |
| Shaft | Ground drill rod (or 1018 cold drawn) | Polished journal and accurate size for 0.02 mm per 10 mm bushing clearance |
| Bushings | SAE 660 bearing bronze, or SAE 841 sintered oil-impregnated bronze | Standard plain bearing on a steel shaft with light oil |
| Turgo thrust washer | Bronze, or PTFE facing at low contact pressure | PTFE cold-flows under load |
| Spacers | POM (Delrin) | Low friction, dimensionally stable |
| Guard window | Polycarbonate sheet | Ductile, clear |

These values are handbook-typical and not verified.

## Hub joint

Bolt the wheel to an aluminum flange (4 x M4 on a 44 mm bolt circle gives under 1 MPa bearing
stress in the plastic at stall torque). Do not rely on a press fit of the nylon bore on the hub.
The nylon bore grows under centrifugal load by u = sigma_hoop r / E while the aluminum hub barely
grows. For the default design at 10,000 rpm the bore opens by about 150 um on diameter, more than
any interference nylon can hold without creeping. Use a press or slip fit only for centering, and
take torque through bolts or a key.

## Balance

ISO 1940 grade G6.3 at 10,000 rpm allows about 0.017 g at the rim of a 0.3 kg wheel; G2.5 allows
40 % of that. For comparison, 0.5 g of extra material at the rim pulls with about 60 N at
10,000 rpm. Balance statically at least (on knife edges or a magnetic balancer) and add or remove
material at the rim ring.

## Runaway and containment

If the belt or the load is lost, the wheel heads toward a large fraction of the jet speed. At
0.8 c (about 370 m/s) the ring stress is about five times what any printed material can take, so
the wheel bursts first. For the default PAHT-CF design the stored energy at the estimated burst
speed is about 2.6 kJ, similar to a rifle round.

`containment_estimate()` gives a rough band thickness from two simple energy rules (shear
plugging by a blunt fragment carrying a third of the energy, and plastic stretching of a quarter of
the band). For 2.6 kJ it gives roughly 9 mm of mild steel, 12 mm of 6061-T6, or 22 mm of
polycarbonate. These are rough, unvalidated estimates that ignore the energy spent crushing the
plastic fragment. Prefer to prevent runaway: keep the load connected during tests, use a fast
shutoff valve on the air, and spin-test new wheels behind a steel band and out of the plane of
rotation.
