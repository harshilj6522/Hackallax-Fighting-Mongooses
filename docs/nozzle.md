# Nozzle design and placement

Numbers come from `python -m hackallax.nozzle_layout` with the baseline config, which assumes:

- A 120 psig regulator at the tank, then the hose and the 5 mm quick-connect (Cd 0.7 assumed).
- The tank blows down with no compressor, and the regulator drops out once the tank falls to about 130 psig.
- A 5.0 mm throat.
- The recommended bucket on a 200 mm pitch diameter: 24 buckets, 108.75 mm tip radius.

The drawing is `cad/nozzle/nozzle_layout.png` and the part is `cad/nozzle/nozzle.step`. Regenerate both with `python -m hackallax.cadgen.nozzle_drawing`.

## Supply seen by the nozzle

The regulator holds 120 psig, and the hose and quick-connect after it drop the pressure further as flow rises. A bigger throat pulls more flow but gets less pressure:

| Throat | Nozzle inlet at start | Flow | Jet speed | Jet power |
|---|---|---|---|---|
| 4.0 mm | 100 psig | 22.2 g/s | 427 m/s | 2.03 kW |
| 4.5 mm | 90 psig | 25.7 g/s | 420 m/s | 2.27 kW |
| 5.0 mm | 79 psig | 28.3 g/s | 411 m/s | 2.39 kW |
| 5.5 mm | 66 psig | 29.8 g/s | 399 m/s | 2.37 kW |

Without a compressor, the 15 gal tank only holds the regulator at 120 psig for part of the run. The stronger the flow, the sooner it drops out. In full simulated runs (20 ohm placeholder load, 4:1 belt, nominal windage):

| Throat | Regulated until | Nozzle inlet start to end | 30 s average | Best 1 s |
|---|---|---|---|---|
| 4.0 mm | 16.4 s | 100 to 50 psig | 345 W | 438 W |
| 4.5 mm | 14.1 s | 90 to 35 psig | 382 W | 534 W |
| 5.0 mm | 12.8 s | 78 to 24 psig | 394 W | 593 W |
| 5.5 mm | 12.2 s | 66 to 16 psig | 383 W | 606 W |

5.0 mm gives the best average and stays within about 3% of the best throat for hose Cd values from 0.6 to 0.8. At 79 psig the jet expands to about 6.15 mm and spreads to about 7.1 mm at the bucket. That is what the bucket was designed for, so the bucket stays as drawn.

## Internal profile

| Feature | Value | Reason |
|---|---|---|
| Inlet | Female 1/4 NPT port, 7/16 in tap drill, about 10 mm of thread, 14 mm deep | The supplied quick-connect plug threads in; its bore opens to about 8 mm |
| Inlet bore | 8 mm, running from the port to the cone | Matches the plug bore so there is no step in the flow |
| Converging cone | 20 deg half angle, 4.1 mm long | Smooth enough to keep Cd near 0.95, short enough to cut with a drill point or cone cutter |
| Throat | 5.0 mm, 1.0 mm land | Best throat for this supply |
| Diverging cone | 8 deg half angle, 2.9 mm long | Under the 10 to 12 deg where the flow starts to leave the wall |
| Exit | 5.83 mm (area ratio 1.36) | Fully expanded at the run-mean inlet pressure of about 60 psig |

At the start the jet leaves under-expanded, with exit pressure 1.24 times ambient, and finishes expanding in the free jet. At the end of the run it is over-expanded at 0.51 times ambient. That is still above the rough 0.4 separation limit, so the flow stays attached.

## Distance to the wheel

The jet runs along the tangent to the pitch circle. The bucket tips sweep a circle of 108.75 mm radius, which crosses the jet line 42.7 mm before the tangent point (sqrt(108.75² - 100²)). Upstream of that crossing, the tip circle curves away below the jet line. The nozzle has to fit in that shrinking gap without the buckets touching it.

- The standoff is measured along the jet, from the nozzle exit to the first contact with the tip circle.
- The tip is 7.8 mm OD: the 5.83 mm exit plus a 1 mm wall. It tapers out at 15 deg to a 22 mm body around the NPT port.
- The closest approach is at the exit lip, where the tip circle drops away faster than the 15 deg taper.
- With 1.5 mm minimum clearance, the shortest possible standoff is 10.9 mm.
- At the chosen 12 mm standoff the clearance is 2.1 mm, which leaves about 1 mm of adjustment toward the wheel.

Standoff matters less than it looks. Of the free jet from the exit to where the bucket is square to it, 42.7 mm is fixed by the wheel geometry and only the standoff is adjustable. Going from 30 mm to 6 mm of standoff gains about 13 W of run average:

| Standoff | Jet at first contact | Jet at square bucket | Simulated avg / best 1 s | Fits |
|---|---|---|---|---|
| 6 mm | 6.6 mm | 10.0 mm | 397 / 598 W | no |
| 9 mm | 6.9 mm | 10.6 mm | 395 / 596 W | no |
| 12 mm | 7.1 mm | 11.2 mm | 394 / 593 W | yes, 2.1 mm clearance |
| 15 mm | 7.3 mm | 11.8 mm | 392 / 591 W | yes |
| 20 mm | 7.7 mm | 12.8 mm | 389 / 587 W | yes |

The jet spreading and entrainment figures come from rough models (`nozzle.jet_spread`, `losses.jet_entrainment`). What the table shows reliably is the trend: a few millimetres either way barely matters. Alignment matters more. The jet has to hit the splitter ridge to within about 0.6 mm axially and run on the pitch radius.

## Fitting connection

The organisers' hose ends in a quick-connect coupler. The matching plug has a 1/4 NPT male thread and a 5 mm minimum bore, and it threads straight into the nozzle body's female 1/4 NPT port. Keep plastic line out of this joint. A 1/4 in OD line has about a 4.3 mm bore and would become the choke. Use PTFE tape or thread sealant on the NPT.

The jet reaction at the start is about 11.7 N back along the jet line, plus the hose pull. Clamp the 22 mm body in an aluminum bracket. Give it slotted holes for:

- about 2 mm of axial (shaft-direction) adjustment, to centre the jet on the splitter
- a few millimetres along the jet, to set the standoff
- about 1 mm radially, to put the jet on the pitch radius

The fitting dimensions in the drawing (hex 14.3 mm across flats, coupler about 24 mm OD) are typical values, not measurements. Measure the real plug and coupler.

## Exhaust near the nozzle

At low wheel speed the exhaust leaves the bucket lips going back toward the nozzle, angled only about 15 deg outboard. The inner bucket lips sit at about ±12 mm axially and the 22 mm body reaches ±11 mm, so the exhaust sheet passes close to the body, the hex and the coupler. It moves downstream as the wheel speeds up.

- Keep the body slim near the wheel. The taper already helps.
- Keep brackets and the hose out of the space beside the bucket lips, roughly 14 to 40 mm either side of the wheel mid-plane near the jet.
- Cut the shroud around the nozzle and leave its sides open or ducted, so exhaust isn't thrown back into the buckets.

## Material

| Case | Hoop stress at the NPT thread root (13.7 mm in the 22 mm body) | Hoop stress at the throat |
|---|---|---|
| Running, 79 psig | 1.2 MPa | 1.0 MPa |
| Regulator failed open, 225 psig | 3.5 MPa | 2.8 MPa |

Even the failed-regulator case is low for SLS PA12, which allows about 12 MPa. Pressure alone doesn't rule out a printed nozzle. The concerns are:

- **Throat accuracy.** SLS and FDM tolerances of about ±0.3 mm are roughly ±12% of throat area at 5 mm. Print the throat at 4.5 mm and drill or ream it to 5.0 mm.
- **Porosity.** SLS PA12 can weep air at these pressures unless the walls are thick or sealed.
- **Threads.** An NPT thread tapped into nylon wears and creeps, and a tapered thread can split the body. A brass insert or a metal body is better.

A brass or 6061 body machined on a lathe is the preferred part. An SLS PA12 body that is reamed, sealed and proof tested at 1.5 times tank pressure behind a shield works as a prototype. `docs/materials-plan.md` has the details.

## Bench checks

- Measure the throat after drilling. Run a flow or pressure-decay test through the hose and feed it to `supply.fit_restriction` to get the real hose Cd. That also tells you whether 4.5 or 5.0 mm is the better throat.
- Read the pressure at the nozzle port with a gauge tee during a short burst. The model expects about 79 psig at the start.
- Turn the wheel by hand with the nozzle in place and check the clearance at the exit lip with a feeler gauge.
- Set the jet on the splitter with the alignment gauge. A short low-pressure burst shows the split on a piece of tape stuck in the bucket.
