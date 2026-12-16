# Animation

## Tracks
`item.key(prop, [(t, value), ...], ease)` animates any property: `x`, `y`, `rot` (degrees), `scale`, `opacity`, `draw` (0 to 1, for lines and pointers).

Shortcuts:
- `item.fade_in(t, dur)` and `item.fade_out(t, dur)`.
- `item.move(t0, t1, x0, y0, x1, y1)`.
- `item.grow(t0, t1)`: draw-on for pointers, trails and leaders.

Easing: `ease` (smooth start and end), `linear`, `in`, `out`.

## Timing
- Small objects and labels: 0.3 to 0.8 s.
- Large objects, cameras and map pans: 1 to 3 s.
- Pointers draw on in 0.5 to 0.7 s, after their label appears.
- Hold any text or key object on screen for at least 2 s before the next change.

## Paths
`item.follow(points, t0, t1, fps, ease, orient=True, rot_offset=0)` moves an item along a polyline in scene pixels, at constant arc-length speed, and rotates it to face the direction of travel. Use `great_circle()` points converted through a `MapProjection` for flights. Unwrapped headings avoid the spin-the-long-way bug.

## Trails
`fly_path(..., trail_color=...)` draws the flown path. The trail grows with the flight and stays for 0.6 s after arrival. Use the alert colour for missiles and the accent colour for aircraft, so the trail does not look like a pointer.

## Scene transitions
- Fade through a shared object (the same box or screen in both scenes).
- Camera moves are not built in yet. Simulate a pan by moving the map layers together (shift the projection's offset `ox`, `oy` in each frame's builder), or cut between two framings.
- Keep objects on the same ground line between scenes that show the same place.

## Checks before render
- Play the timeline at a quarter speed with the still-check: nothing pops, nothing passes through another object, text stays readable for its whole time.
- QA samples every half second. Fix every overlap it reports.
