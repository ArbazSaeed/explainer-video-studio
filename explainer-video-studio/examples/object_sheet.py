"""Contact sheet of every object in the library, for the storyboard check.

Run: python3 examples/object_sheet.py OUT_DIR
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
from studio import Scene
from studio.objects import (place, server_rack, data_hall, router, phone, box3d, rocket, missile,
                            jet, ship, car, house, text_label)

out = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(out, exist_ok=True)
sc = Scene(1600, 900, fps=24, style=sys.argv[2] if len(sys.argv) > 2 else "clean-infographic")
cells = [
    ("server_rack", server_rack, dict(w=140, h=300, units=9)),
    ("data_hall", data_hall, dict(w=420, h=300, racks=4)),
    ("router", router, dict(w=200, h=150)),
    ("phone", phone, dict(w=150, h=300)),
    ("box3d", box3d, dict(w=220, h=200, label="Core Router")),
    ("rocket", rocket, dict(w=90, h=260)),
    ("missile", missile, dict(w=50, h=200)),
    ("jet", jet, dict(w=300, h=150)),
    ("ship", ship, dict(w=300, h=150)),
    ("car", car, dict(w=240, h=130)),
    ("house", house, dict(w=160, h=160)),
]
x, y = 40, 60
row_h = 0
for i, (label, fn, kw) in enumerate(cells):
    if x + kw["w"] > sc.w - 40:
        x, y = 40, y + row_h + 90
        row_h = 0
    extra = {k: v for k, v in kw.items() if k not in ("w", "h")}
    place(sc, label, "object", fn, w=kw["w"], h=kw["h"], x=x, y=y, t0=0, t1=5, **extra)
    place(sc, f"name_{label}", "label", text_label, w=sc.w, h=sc.h, x=x + kw["w"] / 2, y=y + kw["h"] + 28,
          t0=0, t1=5, text=label, size=18, anchor="middle")
    x += kw["w"] + 60
    row_h = max(row_h, kw["h"])
sc.duration = 5
sc.still(1.0, os.path.join(out, "object_sheet.png"))
sc.qa(duration=5, max_onscreen_words=40)
text, _ = sc.report()
print(text)
