# Object library

Each builder: `builder(style, w, h, progress=1.0, **kw) -> (svg, parts)`. Coordinates are local (0,0 top-left). Parts are in draw order. Place with `place(scene, name, layer, builder, w=, h=, x=, y=, t0=, t1=, **kw)`.

| Builder | Parameters | What it draws | Parts that QA checks |
|---|---|---|---|
| `server_rack` | `units=10` | housing, rails, drive bays, LEDs in each unit | housing, lights host = housing |
| `data_hall` | `racks=5` | back wall, cooling duct, floor, rack row | racks' parts, prefixed `r0_`... |
| `router` | none | body, vents, two antennas with tips, LED row | body, LEDs host = body |
| `phone` | `tiles=(...)`, `time_text` | body, screen, notch, status bar, app tiles | text in screen and tiles, fitted |
| `box3d` | `label`, `depth=0.18` | isometric box with top and side faces, fitted label on the front | label host = front |
| `rocket` | `flame=True` | nose cone, body, fins, window, exhaust flame behind | body container |
| `missile` | `flame=True` | slim body, nose, fins, exhaust flame | body container |
| `jet` | none | side-view jet: fuselage, wings, tail, engine, cockpit | fuselage container |
| `ship` | none | hull, bridge, funnel | hull container |
| `car` | none | body, glass, wheels | body container |
| `house` | `lit_windows=2` | walls, roof, door, lit windows | windows host = walls |
| `leader` | `x0,y0,x1,y1`, `width`, `dot=True` | thin pointer and end dot, draws on with progress | pointer as line (width checked) |
| `text_label` | `text`, `size`, `color`, `anchor` | free text, measured | label (word count) |
| `subtitle` | `text` | 3-4 word subtitle, no background | subtitle |

## Orientation

- Rocket and missile are drawn pointing up. Use `rot_offset=90` in `fly_path` or `follow`.
- Jet, ship and car are drawn pointing right. Use `rot_offset=0`.

## Adding a new object

1. Write the builder with the same signature. Use local coordinates.
2. Draw shadows first, then the housing, then the parts that sit on it.
3. Return a parts list in the same draw order. Name every text part and set `host`.
4. Fit any label with `label_in_box(text, box, fill)`. Never hand-place text into a box.
5. Add it to `examples/object_sheet.py` and check the contact sheet.
6. Run `tests/test_qa.py` and the sheet's QA.

## Realism guidance (2D)

- Real proportions first: a car is about 2.2 times as long as it is tall; a server rack is about 2 to 2.5 times as tall as it is wide; a phone is about 2 times as tall as it is wide.
- Three to five meaningful parts minimum: an object recognisable only from its label fails.
- One light side and one shadow side, a contact shadow, and no glow.
- Use the style's `shade` value for highlights and `shadow_opacity` for shadows.
