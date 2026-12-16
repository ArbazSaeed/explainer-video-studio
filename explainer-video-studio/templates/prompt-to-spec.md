# Turning a prompt into a scene plan

## Prompt fields to capture
- **Topic and purpose:** what should the viewer understand at the end?
- **Style:** a style name from `styles/` (for example "night-tactical"). If none is named, use `clean-infographic` and say so in one line.
- **Length:** target seconds. Default 60 to 120 seconds for a map video, 3 to 6 minutes for an explainer.
- **Geography:** country, region, city, river. Note which need highlighting and which only need a dot.
- **Objects:** which devices, vehicles, aircraft, missiles or buildings appear, and whether they move.
- **Text:** whether the user wants any on-screen words beyond subtitles. Default is none beyond names of places.
- **Audience and language:** for narration and subtitles.

## Example: map video with a missile and a river

Prompt: "Make a 60 second night-tactical map video about the example country's major cities, highlight the Indus, and show a missile flying from Islamabad to Karachi."

Plan:
1. Scene 1 (0 to 8 s): the example country highlighted in the country map. Hero: the country outline. No text except the subtitle "the example country and its cities".
2. Scene 2 (8 to 20 s): Cities appear one by one with pointers. Hero: the cities. Max 4 labels, each drawn after the previous one.
3. Scene 3 (20 to 32 s): The Indus River highlighted with a pointer to the river at Multan. Hero: the river.
4. Scene 4 (32 to 52 s): Missile from Islamabad to Karachi along a great-circle arc, trail in alert colour. Hero: the missile. Subtitle "Flight path over the example country".
5. Scene 5 (52 to 60 s): Return to full country view. Subtitle only.

Each scene gets an entry in `scene-plan.json`, then a build file in `examples/` style with `scene.qa()` run before the still.

## Example: data-centre explainer

Prompt: "A 45 second clean-infographic video on how a router sends a message to a data centre. Show the router, the racks and the phone."

Plan:
1. Phone sends a message (hero: phone). Subtitle "Your message leaves".
2. Router receives it (hero: router, LED blink). Subtitle "Router reads the address".
3. Data hall receives it (hero: racks with lights). Subtitle "Racks store the data".
4. Reply travels back (hero: phone). Subtitle "Reply arrives instantly".

Each scene uses at most one label, if any, and no more than two supporting objects.
