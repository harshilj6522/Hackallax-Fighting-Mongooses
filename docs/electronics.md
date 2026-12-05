# Generator and load selection

`hackallax/electronics.py` picks the dyno motor and the load bank wiring. It runs `simulate` with each motor in place of the placeholder generator, for every wiring of the load bank, and checks current, motor speed, wheel speed and resistor power. It does not change `baseline.toml`.

```bash
python -m hackallax.electronics --ratio 4
python -m hackallax.electronics --ratio 4 --bank 1:6,10:4 --overspeed 0.1
```

A full run takes about 75 s.

## How the load sets the wheel speed

The generator makes E = Ke × rpm. The current is I = E / (Rw + RL), and the brake torque on the shaft is Kt × I. A low RL draws more current and brakes harder, so the wheel runs slower. A high RL brakes less, so the wheel runs faster. RL and the drive ratio both set the wheel speed, so a change in one can be matched by a change in the other.

The score against RL is flat near its best. At 4:1, anything from 24 to 34 ohm scores within about 1.5 % of the best (481 W). An open load (RL infinite) removes the brake entirely.

## Checks

A wiring passes if all of these hold over the whole run:

- motor current at or below its continuous rating
- motor speed at or below its rated speed (`--overspeed` allows more)
- wheel speed at or below the burst estimate from `structures.check_rotor` divided by 1.5 (`--burst-margin`)
- power in each resistor at or below 1,000 W

The chosen wiring must also pass with low bucket windage (`bucket_cd="low"`). Less drag lets the wheel and generator run faster than the nominal model says, so this is the case that limits RL from above.

## Motor screening

The deciding number is how much torque the motor can return at its current limit, Kt × Imax. Through the drive this has to hold the wheel at a speed both parts can survive.

| Motor | Kt × Imax | Kt × Imax × rated speed | Result at 4:1 |
|---|---|---|---|
| Pittman 12 V | 0.15 N m | 46 W | Rejected. Motor runs to about 3,800 rpm and the wheel to about 15,000 rpm at the best wiring. |
| Pittman 24 V | 0.18 N m | 57 W | Rejected, same reason. |
| Baldor 1 hp | 3.08 N m | 808 W | Marginal. At 8 ohm it draws 9.5 A of 9.7 A at nominal windage and fails the low-windage case. |
| Baldor 2 hp | 6.82 N m | 1,785 W | Usable, with margin on current and speed. |

## Current selection

Inputs: baseline config on 2026-12-05 (120 psig regulator, 5 mm throat, shroud, PA6-CF wheel) with the drive at 4:1, load bank 6 × 1 ohm and 4 × 10 ohm.

| Item | Value |
|---|---|
| Motor | Baldor 2 hp (CDP3590) |
| Load | 30 ohm, three 10 ohm resistors in series |
| Score, nominal windage | 481 W average, 727 W best 1 s |
| Score, low windage | 571 W average |
| Peak current and voltage | 4.9 A, 148 V (5.4 A at low windage) |
| Motor and wheel speed | 2,099 and 8,397 rpm (2,307 and 9,228 rpm at low windage) |
| Power per resistor | 242 W of 1,000 W |
| Wire | 14 AWG or heavier |

This bank has no wiring between 26 and 30 ohm. For testing, start at 24 ohm (2 × 10 + 4 × 1 in series) and step up to 30 ohm while watching motor speed and current. Settings up to 34 ohm pass. At 35 ohm and above the motor reaches its rated speed at low windage.

## Load loss

With the load opened at 5 s and low windage, the wheel passes the burst margin (about 11,000 rpm) about 0.4 s later and heads for about 19,500 rpm. The open-circuit voltage reaches about 350 V. No air valve acts that fast, so the protection is to keep the load from opening:

- Every wiring in the useful range is a single series string, so one bad connection opens it. Use bolted ring lugs, doubled jumpers between resistor terminals, and strain relief.
- Measure the string with a meter before each run and move each connection while watching the reading.
- Rate connectors, probes and insulation for at least 700 V DC.
- The containment band is required. A belt or gear failure gives the same runaway.
- Whether a separate bleed resistor across the generator terminals is allowed is an open question for the organizers.

## Estimates and open items

- The armature inertias in `MOTORS` are guesses, not datasheet values.
- The generator model has no armature inductance or brush drop. Both are small at these speeds.
- The 1.5 margin on the burst estimate is a choice, not a standard.
- The drive ratio in `baseline.toml` is still 5:1. At 5:1 the best wiring with this bank is about 19 to 20 ohm; rerun with `--ratio 5` to check.
