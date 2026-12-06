# Generator and load selection

`hackallax/electronics.py` picks the dyno motor and the load resistor. It runs `simulate` with each dyno motor in place of the placeholder generator and checks current, motor speed, wheel speed and resistor power. It does not change `baseline.toml` or any other module.

```bash
python -m hackallax.electronics --ratio 6 --bank 10:1   # one motor and one 10 ohm resistor
python -m hackallax.electronics --sweep                  # power against R for 4, 5, 6 and 6.5:1, saves the plot below
python -m hackallax.electronics --brake --ratio 6        # stopping the wheel with the generator after a run
python -m hackallax.electronics --ratio 4                # full load bank search (6 x 1 ohm, 4 x 10 ohm)
```

The challenge requires one of the four dyno motors. The example motors in `generator.py` (treadmill, scooter, hobby) are not allowed on the dyno. `electronics.to_dc_machine(MOTORS[-1])` gives the Baldor 2 hp as a `generator.DCMachine`, so the gear-matching tools in `generator.py` can use it.

## Current selection

The load is now a single resistor, 1 ohm or 10 ohm, so it can be swapped quickly between teams.

| Item | Value |
|---|---|
| Motor | Baldor 2 hp (CDP3590) |
| Load | one 10 ohm resistor |
| Drive ratio | 5.16:1 (19/98 gears, baseline since 2026-12-05). 15/98 (6.53:1) gave 496 / 740 W but its pinion does not clear the outer flange |
| Score | 447 W average, 683 W best 1 s (490 / 758 W at low windage) |
| Peak current | 8.3 A of 10 A (8.7 A at low windage); about 6.4 A average over 30 s |
| Peak voltage at the load | 83 V (87 V at low windage) |
| Motor and wheel speed | 1,213 and 6,256 rpm (1,278 and 6,591 rpm at low windage) |
| Power in the resistor | up to about 683 W (758 W at low windage), rating 1,000 W |
| Wire | 14 AWG or heavier |

Inputs are the baseline on 2026-12-05 (120 psig regulator, 5 mm throat, shroud, PA6-CF wheel, 19/98 gears with the mesh loss in `simulate`). The sweep and braking tables below are older and use 6:1.

1 ohm is not usable. At 4:1 it passes the limits but brakes the wheel to about 730 rpm and gives 48 W. At 5:1 and above it draws more than 10 A.

## Power against resistance

![Power and current against load resistance](electronics_r_sweep.png)

Each point is a full 30 s run with the Baldor 2 hp. Filled markers stay inside every limit at nominal and at low windage. Hollow markers fail at least one: current above 10 A on the left, wheel speed above the burst margin or motor above 2,500 rpm on the right.

| Ratio | Best single R | 30 s average | Best 1 s | At 10 ohm |
|---|---|---|---|---|
| 4:1 | 30 ohm | 481 W | 727 W | 340 W |
| 5:1 | 20 ohm | 493 W | 738 W | 435 W |
| 6:1 | 12.5 ohm | 498 W | 745 W | 487 W |
| 6.5:1 | 10 to 12.5 ohm | 498 W | 744 W | 498 W |

The best score is about the same, near 500 W, at every ratio. What moves is the resistance that reaches it. The wheel sees the generator as viscous drag b = Kt Ke / (N² (Rw + RL)), so the same wheel speed needs about the same N² (Rw + RL). With RL fixed at 10 ohm, a ratio of 6 to 6.5:1 puts the wheel near its best speed. Below that ratio, 10 ohm brakes the wheel too hard.

## How the load sets the wheel speed

The generator makes E = Ke × rpm. The current is I = E / (Rw + RL), and the brake torque is Kt × I. A low RL draws more current and brakes harder, so the wheel runs slower. A high RL brakes less and the wheel runs faster. Low windage is the fast case, so it sets the upper limit on RL.

## Checks

A setting passes if all of these hold over the whole run, at nominal and at low bucket windage:

- motor current at or below its continuous rating
- motor speed at or below its rated speed (`--overspeed` allows more)
- wheel speed at or below the burst estimate from `structures.check_rotor` divided by 1.5 (`--burst-margin`)
- power in each resistor at or below 1,000 W

## Motor screening

The deciding number is the torque the motor can return at its current limit, Kt × Imax.

| Motor | Kt × Imax | Kt × Imax × rated speed | Result |
|---|---|---|---|
| Pittman 12 V | 0.15 N m | 46 W | Rejected. The wheel overruns it to about 3,800 motor rpm and 15,000 wheel rpm. |
| Pittman 24 V | 0.18 N m | 57 W | Rejected, same reason. |
| Baldor 1 hp | 3.08 N m | 808 W | Marginal with the full bank. With 10 ohm at 4:1 it runs 2,604 rpm, over its rating, and 2,983 rpm at low windage. |
| Baldor 2 hp | 6.82 N m | 1,785 W | Usable, with margin on current and speed. |

## Stopping the wheel after a run

Leave the load connected and shut the air. The generator then brakes the wheel by itself. With no air, the drag b gives an exponential slow-down with time constant tau = J / b. Windage and the motor's no-load torque make it faster than this.

Baldor 2 hp at 6:1, from 8,000 rpm at the wheel, J = 1.6 g m² (from `structures`) plus the armature guess:

| Load | tau | Time to 10 % speed | First current |
|---|---|---|---|
| 1 ohm | 0.20 s | 0.5 s | 64 A, over the 10 A limit |
| 5 ohm | 0.74 s | 1.7 s | 17 A, over the limit |
| 10 ohm | 1.42 s | 3.3 s | 9.1 A |
| 20 ohm | 2.77 s | 6.4 s | 4.7 A |

The 10 ohm run load is already a good brake: the wheel drops to 10 % speed in about 3 s and the current starts at the running value. About 600 J goes into the resistor (the table above is for 6:1; with 19/98 from 6,590 rpm it is about 2.5 s, 8.7 A and 410 J), which is less than one second at its rating. Switching to 1 ohm or shorting the terminals stops the wheel faster but sends 60 A or more through the motor brushes. That can arc the commutator and is the dyno owner's motor, so don't do it.

The order at the end of a run is: close the air valve, keep the load connected, wait for the wheel to stop, then disconnect anything. Opening the load with air on is the dangerous case below.

## Load loss

With the load opened early in the run (2 to 8 s) and low windage, the wheel passes the burst margin (about 11,000 rpm) about 0.8 s later with 19/98 (0.35 to 0.5 s with 15/98) and heads for about 19,600 rpm. The generator then turns about 3,800 rpm against 2,500 rpm rated, and the open-circuit voltage reaches about 270 V (215 V with 15/98). An earlier version of this page said 350 V, which was wrong. If the load opens late (15 s), falling tank pressure holds the wheel to about 16,000 rpm. No air valve acts that fast, so the protection is keeping the load connected:

- A single resistor has two connections. Use bolted ring lugs and strain relief, and double the leads if the terminals allow it.
- Measure the resistor with a meter before each run and move each lead while watching the reading.
- Rate connectors, probes and insulation for at least 500 V DC.
- Ask the organizers for the Baldor's maximum mechanical speed; a runaway takes it about 50% over rated.
- The containment band is required. A gear failure gives the same runaway.

## Estimates and open items

- The armature inertias in `MOTORS` are guesses, not datasheet values.
- The generator model has no armature inductance or brush drop.
- The 1.5 margin on the burst estimate is a choice, not a standard.
- The sweep uses the belt loss in `simulate`. Rerun it once the gear mesh loss is wired in (`INTEGRATION.md`).
- The 19/98 pair (5.16:1) is checked in `gears.py`: +132% pinion margin on 4+3 plates at 822 W and 7,620 rpm, 200 mm gear, 117.26 mm centers with the profile shift (`cad/final/gears/README.md`).
