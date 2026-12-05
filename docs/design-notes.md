# Hackallax air engine: impulse wheel design notes (summary for tool builders)

Pelton or Turgo wheel driving a brushed PM DC generator through a 4:1 belt (wheel turns 4x generator).
First-pass estimates from a quasi-steady blowdown model.

- Air: 15 gal tank at 225 psig, compressor off. 1/4 in hose with 1/4 in industrial quick-disconnects,
  modeled as a 4 mm equivalent orifice, Cd 0.8. Polytropic tank blowdown n = 1.25. 30 s run.
- Score: electrical power into load resistor, 30 s average and best 1 s window. (Electronics owned by another person.)
- Nozzle: 3.5 mm throat. Inlet at start ~186 psig (tank 225). PR 13.7, isentropic work 155 kJ/kg,
  ideal jet 557 m/s, model uses 466 m/s (70% of ideal KE, converging nozzle). Expanded Mach 2.36,
  area ratio 2.31, expanded jet ~5.3 mm, design jet d = 6 mm. Short diverging section (exit ~5 mm).
  Nozzle tip 10-15 mm from blades. Aluminum or brass.
- Pelton efficiency eta = 2 (U/c)(1-U/c)(1 + k cos beta), k ~ 0.5 for air, beta = 15 deg (165 deg bucket).
- Wheel: 200 mm pitch diameter, max ~9,600-10,000 rpm, rim 100 m/s, U/c at start 0.21, eta ~0.51.
- Rotor stress: solid disc center sigma = (3+nu)/8 rho U^2 ~ 4.3 MPa; thin rim sigma = rho U^2 ~ 10 MPa (PA12 1,010 kg/m3).
  2 g bucket at 100 mm, 10,000 rpm -> ~200 N on root. Tie buckets into a rim, balance the wheel.
- Pelton buckets (d = 6 mm jet): width 4-5d, radial length 2-3d, depth 0.8-1.2d, jet ratio m = D/d = 33,
  Tygun count z = 0.5 m + 15 ~ 30, pitch pi D / z = 21 mm, splitter deflection 165 deg.
- Turgo: jet 20 deg to wheel plane, 20-24 blades, inlet angle beta1 = atan(c sin a / (c cos a - U)),
  25.3 deg at U=100, 22.9 at 60, 21.5 at 33; exit 15-20 deg; axial thrust ~ mdot c sin 20 ~ 5 N.
- Predicted run (Pelton, 2 hp Baldor Ke 0.0715 V/rpm, Kt 0.682, Rw 0.494, Tnl 0.48 N m, R_L 20 ohm):
  0 s: tank 225 psig, nozzle in 186, mdot 0.030 kg/s, wheel 9,600 rpm, P 1.4 kW
  15 s: 132 / 108 psig, 0.019 kg/s, 5,700 rpm, 490 W
  30 s: 78 / 62 psig, 0.013 kg/s, 3,100 rpm, 150 W
  avg ~585 W, 1 s peak ~1.36 kW. Not modeled: windage, belt and bushing losses, spin-up.
- Bearings: plain oil-lubricated bronze bushings on a 6-8 mm polished steel shaft, clearance ~0.02 mm per 10 mm,
  length 1.5-2 d, light machine oil. Turgo thrust on a bronze/PTFE washer.
- Build: the team prints in Bambu nylon (carbon/glass filled, e.g. PAHT-CF / PA6-CF / PA6-GF) on a Bambu
  printer (256 x 256 mm bed on X1C/P1S/A1; H2D is 350 x 320). Wheel is printed flat. Considering 200-250 mm.
  Key finding: rim hoop stress depends only on rim speed U (rho U^2); operating point depends on D x belt ratio.
  Runaway (belt or load lost) approaches a large fraction of c (~370 m/s) and bursts any printed wheel -> containment.
- The team's main worry: minimizing losses in and around the Pelton wheel.

These are the original notes. What has changed since (regulator, 5 mm throat, belt to gears, PA6-CF wheel and shroud, Baldor 2 hp with 10 ohm) is in the README design log.
