"""Demo: data hall, router, phone and a labelled box with QA.

Run:  python3 examples/demo_datacenter_box.py OUT_DIR
Writes a still (storyboard) and a QA report. Every label is fitted with real font metrics, so
no text can spill out of its box; lights are listed after their housings.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
from studio import Scene
from studio.objects import data_hall, router, phone, box3d, subtitle, place

out = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(out, exist_ok=True)

sc = Scene(1280, 720, fps=24, style="clean-infographic")
place(sc, "hall", "object", data_hall, w=620, h=400, x=40, y=150, t0=0, t1=8, racks=5)
place(sc, "router", "object", router, w=180, h=140, x=720, y=180, t0=0, t1=8)
place(sc, "phone", "object", phone, w=150, h=290, x=980, y=150, t0=0, t1=8,
      tiles=("Maps", "Mail", "Photos", "Music"))
place(sc, "box", "object", box3d, w=220, h=200, x=720, y=400, t0=0, t1=8,
      label="Core Router")
place(sc, "sub", "subtitle", subtitle, w=sc.w, h=sc.h, x=sc.w / 2, y=sc.h - 60,
      t0=0, t1=8, text="Data flows through racks")

sc.duration = 8
sc.still(3.0, os.path.join(out, "still_datacenter.png"))
sc.qa(duration=8, max_onscreen_words=12)
text, _ = sc.report()
open(os.path.join(out, "qa_report.txt"), "w").write(text + "\n")
print(text)
print("STILL", os.path.join(out, "still_datacenter.png"))
