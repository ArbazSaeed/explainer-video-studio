# Text and labels

## Budget
- At most 12 words of on-screen text at any moment, excluding subtitles.
- Subtitles: 3 to 4 words. Bottom third. No background box.
- One label per object at most, and only when the label names something the viewer needs.

## How text is kept inside boxes
1. `fit_text(text, box_w, box_h, max_size, min_size, max_lines)` finds the largest size and the line wrap at which the text fits with 8 percent padding on each side. It raises `ValueError` if no size fits, so a failure is visible rather than hidden.
2. `label_in_box(text, box, fill)` uses `fit_text` and centres the result in the box. It returns the SVG and the measured bounding box.
3. Object builders use `label_in_box` for every label they draw (phone tiles, status bar, box face).
4. QA checks that every text part sits inside its declared host, and reports the spill if one does.

## Pointer labels
- Pointer labels are free text beside a pointer. Place them at least 16 px from the target dot and at least 6 px from any other label.
- Start the pointer 4 px from the label's edge, never inside the text.

## QA reports for text
- `text overlap at t=Xs`: two text items are on top of each other. Move one, shorten it, or change its time.
- `text ... spills outside its box`: a hand-placed label is larger than its container. Use `label_in_box()`.
- `N on-screen words at t=Xs`: too much text on screen. Remove a label or split the scene.

## Fonts
DejaVu Sans is used by default, with Liberation Sans as the fallback. Both are free and present on most Linux systems. Change `FONT_FAMILY` in `core.py` for another installed font, and check the still after any change.
