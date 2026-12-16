---
name: explainer-video-studio
description: Build finished explainer videos with real-data maps, object scenes and motion graphics, using only free tools and no 3D software. Use for any request to make a video about a country, city, river, route, technology, device, network, data centre, machine, vehicle, aircraft, missile or rocket, with a chosen visual style (for example "night-tactical" or "cartoon-3d"). Covers the script, scene plan, object library (servers, routers, phones, boxes, cars, ships, jets, missiles, rockets, houses), real country, province and city maps, rivers, exact pointer lines, flight paths, pacing and minimal on-screen text, plus automatic QA that catches text outside boxes, lights outside housings, bold lines and cluttered frames. Works on CPU-only machines.
---

# Explainer Video Studio

A vector scene engine for explainer videos. Every object is drawn from code, every label is measured with real font metrics before it is placed, and every frame can be checked automatically before a video is rendered. No Blender, no GPU, no paid service.

## What this skill does, and what it does not

It does: flat and stylised 2D objects with shading; real-data maps (countries, cities, rivers, and provinces when the user supplies a GeoJSON file); pointers that land on exact coordinates; objects that fly along great-circle or custom paths; style presets chosen by name in the prompt; scene plans, storyboard stills, QA and MP4 rendering.

It does not: photorealistic 3D, realistic human faces or lip-sync from a 3D rig, or 3D camera moves. If the user asks for a photoreal look, say so, render the closest style (`realistic-muted`), and offer a 3D route only if they supply that tool.

## Workflow

1. **Read the prompt for four things:** topic, style (name it, or use `clean-infographic`), length, and whether the video is a map video, an object video, or both. Ask only what changes the plan. Read the style list with `python3 -c "import sys; sys.path.insert(0,'lib'); from studio.styles import list_styles; print(list_styles())"`.
2. **Research and script.** Hook in the first 5 seconds. Fact-check and keep sources. One idea per sentence. See `references/storytelling-and-pacing.md`.
3. **Scene plan.** Fill `templates/scene-plan.json`. For each scene record its one idea, hero object or map view, what it adds compared with the previous scene, and its on-screen text (or none). Run the validator:
   `python3 scripts/validate_scene_plan.py plan.json --stage storyboard`
4. **Build each scene in code.** Copy the nearest example in `examples/` and change it. Use `place()` for objects, `MapProjection` and the map helpers for geography. Give every object a layer: `bg`, `ground`, `back`, `object`, `detail`, `effect`, `leader`, `label`, `subtitle`.
5. **QA before any render.** Call `scene.qa(duration=...)`. Fix every error. Re-run until the report says PASS. QA checks run on every scene and cannot be skipped to save time.
6. **Storyboard.** Write numbered stills with `scene.still(t, path)` for every scene, plus a contact sheet. Inspect each one. If the profile requires approval, wait for it.
7. **Preview render.** `scene.render(path, scale=0.5, crf=26, preset="veryfast")`. Check a few frames with `ffmpeg -ss T -i preview.mp4 -frames:v 1 check.png` and inspect.
8. **Final render and assembly.** `scene.render(path)` at full size. Add narration and music with `scripts/assemble_ffmpeg.sh video.mp4 narration.wav final.mp4 [music.mp3]`. Verify with `ffprobe`.

## Text rules (enforced, not just advised)

- Maximum 12 words of on-screen text at any moment, excluding subtitles. QA reports every moment that goes over.
- Subtitles: 3 to 4 words, bottom third, no background box. Use `subtitle()`.
- No headings, chapter labels, numbers or decorative tags on every scene. Add a label only when it names something on screen the viewer needs.
- Labels that sit on an object must go through `label_in_box()` or the object builders. These measure the text and shrink it to fit, so it cannot spill out. Hand-placed `<text>` is checked by QA and flagged if it spills.
- Two text items may not overlap at the same time. QA reports collisions.

## Pointers and lines (enforced)

- Pointers are thin: their width is capped by the style (`max_line_ratio`, about 2 to 3 px at 1080p). QA flags any line over the cap.
- A pointer runs from its label to the exact point it names: the city's coordinates, or the nearest real vertex of a river, computed by `nearest_point()`. It is never placed by eye.
- Pointers draw on with `item.grow()` after their label appears, so the viewer's eye follows the line.

## Lights and layering (enforced)

- Parts are listed in draw order. A housing comes first, then the lights, labels and details that sit on it. QA flags a light drawn behind its housing or sitting outside it. This is the fix for "the light is behind the drive".
- Shadows go first. Every grounded object has a contact shadow.
- Layers keep the background behind the objects and the labels above them.

## Motion

- Objects move with `item.move()`, `item.key()`, or `item.follow(points, t0, t1, fps)`. `follow()` keeps constant speed along the path and rotates the object to face its direction of travel.
- Art drawn pointing up (rocket, missile): `rot_offset=90`. Art drawn pointing right (jet, ship, car): `rot_offset=0`.
- Trails: `fly_path(..., trail_color=...)` draws a thin trail that grows behind the object.
- Easing: `ease` for most moves, `linear` for constant-speed paths, `out` for arrivals.

## Maps

Read `references/maps.md` for the full workflow. In short:

- `load_countries()` and `find_country()`: any country in the bundled Natural Earth data, by name or ISO code.
- `MapProjection(lon0, lat0, lon1, lat1, rect)`: fits the region into a pixel rectangle with the correct aspect ratio.
- `add_countries(scene, proj, countries, highlight=[...])`: highlights only the countries the story is about.
- `load_rivers()` and `add_rivers(..., min_points=40)`: river centrelines. `highlight_river_near()` accents the river that passes a point.
- `load_cities(iso2, min_population)`, `add_city()`, `add_tag()`: cities and named points, each with an exact pointer.
- `add_geojson_regions()`: provinces or districts from a GeoJSON file the user supplies.
- `great_circle()`: realistic flight arcs between two points, with optional lift.

Highlight only the geography the story needs. Use a full-country map only when the country is the subject. For a region within a country, use a tight `MapProjection` rectangle.

## Object library

`references/objects.md` lists every builder, its parameters, and its parts. Current builders: `server_rack`, `data_hall`, `router`, `phone`, `box3d`, `rocket`, `missile`, `jet`, `ship`, `car`, `house`, plus `leader`, `text_label`, `subtitle`. Add a new object by writing a builder with the same signature and listing its parts in draw order.

## Styles

Pick one by name in the prompt. Presets live in `styles/`:

- `clean-infographic`: dark navy, thin precise lines. Default.
- `night-tactical`: near-black, cyan and amber. Missiles, jets, geopolitics.
- `cartoon-3d`: bright sky background, dark outlines, rounded shapes. Characters and playful topics.
- `realistic-muted`: desaturated documentary tones, stronger shadows.

If the prompt names a style that does not exist, say which styles exist and ask. Do not invent one silently. Add a new style by copying a JSON file in `styles/` and editing colours.

## QA

Run `scene.qa(duration, sample_every=0.5, max_onscreen_words=12)` and then `scene.report()`. QA covers: text overlap at any sampled moment; text spilling out of its box; lights outside or behind their housing; bold lines; word budget; objects leaving the frame (warning). `tests/test_qa.py` proves each rule fires on a broken example.

## Limits to tell the user

- Offline river data is coarse and fragmented. For accurate rivers or provinces, the user should supply a free GeoJSON or shapefile, which then goes through `add_geojson_regions()` or a converted file.
- The offline city list covers all GeoNames cities; filter by population for a clean map.
- The look is stylised vector, not photoreal. Say so if the prompt asks for realistic people or real photographs.

## References

- `references/objects.md`: every object, its parameters, its parts, and how to add a new one.
- `references/maps.md`: data sources, projections, rivers, cities, pointers, flight paths, provinces.
- `references/text-and-labels.md`: the text rules, fitting, and what QA reports.
- `references/animation.md`: motion, paths, easing, trails.
- `references/storytelling-and-pacing.md`: script, scene budget, shot and text pacing.
- `templates/prompt-to-spec.md`: how to turn a user prompt into a scene plan.
- `profiles/`: channel rules for a specific project.
