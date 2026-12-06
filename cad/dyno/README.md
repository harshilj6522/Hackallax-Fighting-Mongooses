# Dyno interface geometry

STEP files supplied by the organizers with the challenge spec (exported 2026-12-03 from Autodesk). They are reference geometry, not team designs.

| File | Contents |
| --- | --- |
| `Spline_Geometry.step` | The male spline hub on the dyno motor shaft and the matching female socket |
| `Motor_Mount_Geometry.step` | The round mount for the small (Pittman) motors |

Spline hub, from the spec: 6 straight-sided teeth 60 deg apart, major diameter 32.0 mm, minor 28.0 mm, tooth width 7.0 mm, 0.5 mm corner radii, sticking out 33 mm past the mount face with a 1 mm lead-in taper. The socket in the file is 32.5 mm major, 28.5 mm minor, 7.5 mm slots and 32 mm deep, which leaves 0.25 mm on every face. Adjust for the printer or the laser kerf.

Small-motor mount, from the spec: flat front face 150 mm across, four M5 threaded inserts on a 130 mm bolt circle, 90 deg apart, 6.7 mm long, with the spline hub centred on the face. The spec gives no mount for the large Baldor motors; ask the organizers how those are held and at what shaft height.

The engine's output (the 97-tooth gear on the generator side) carries the female socket and slides over the hub. The team's engine does not couple to the bare motor shaft.
