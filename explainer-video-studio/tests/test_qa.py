"""Tests that the QA catches the defects seen in earlier storyboards, and passes clean scenes.

Run: python3 tests/test_qa.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
from studio import Scene
from studio.core import Part, text_svg, fit_text, label_in_box
from studio.objects import place, box3d, server_rack, text_label

FAILS = []


def expect(cond, name):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def errors(sc):
    return [m for lvl, m in sc.issues if lvl == "ERROR"]


# 1. text placed by label_in_box never spills out of its box
svg, bb = label_in_box("A much longer label that must wrap", (0, 0, 120, 60), "#fff", max_size=40)
expect(bb[2] <= 120 and bb[3] <= 60 and bb[0] >= 0 and bb[1] >= 0,
       "label_in_box keeps text inside its box")

# 2. fit_text refuses when it cannot fit (no silent overflow)
try:
    fit_text("ANOTHERVERYLONGWORDTHATCANNOTFIT", 40, 20, min_size=10)
    expect(False, "fit_text raises when text cannot fit")
except ValueError:
    expect(True, "fit_text raises when text cannot fit")

# 3. manually placed oversize text is flagged as spilling out of its box (the reported defect)
sc = Scene(1280, 720)
from studio.core import LAYERS
parts = [Part("card", (100, 100, 300, 200), "container"),
         Part("title", (100, 90, 420, 240), "text", "card", text="Way too wide")]
sc.add("card_bad", "object", lambda s, st: "", parts=parts)
sc.check_static()
expect(any("spills outside" in m for m in errors(sc)), "manual text outside box is flagged")

# 4. a light drawn behind its housing (list order wrong) is flagged
sc = Scene(1280, 720)
parts = [Part("light", (10, 10, 20, 20), "light", "housing"), Part("housing", (0, 0, 100, 100), "container")]
sc.add("rack_bad", "object", lambda s, st: "", parts=parts)
sc.check_static()
expect(any("drawn behind its housing" in m for m in errors(sc)), "light drawn behind housing is flagged")

# 5. a light outside its housing is flagged
sc = Scene(1280, 720)
parts = [Part("housing", (0, 0, 100, 100), "container"), Part("light", (150, 10, 160, 20), "light", "housing")]
sc.add("rack_out", "object", lambda s, st: "", parts=parts)
sc.check_static()
expect(any("outside its housing" in m for m in errors(sc)), "light outside housing is flagged")

# 6. a bold leader line is flagged against the style cap
sc = Scene(1280, 720, style="clean-infographic")
parts = [Part("pointer", (0, 0, 10, 10), "line", line_w=9.0)]
sc.add("leader_bold", "leader", lambda s, st: "", parts=parts)
sc.check_static()
expect(any("style cap" in m for m in errors(sc)), "bold leader line is flagged")

# 7. too many on-screen words at one time is flagged in QA
sc = Scene(1280, 720)
words = " ".join(["word"] * 20)
sc.add("crowded", "label", lambda s, st: "", parts=[Part("t", (0, 0, 10, 10), "text", text=words)], t0=0, t1=2)
sc.duration = 2
sc.qa(duration=2, max_onscreen_words=12)
expect(any("on-screen words" in m for m in errors(sc)), "too many on-screen words is flagged")

# 8. two text items overlapping in time are flagged
sc = Scene(1280, 720)
sc.add("a", "label", lambda s, st: "", parts=[Part("ta", (0, 0, 100, 40), "text", text="A")], t0=0, t1=2)
sc.add("b", "label", lambda s, st: "", parts=[Part("tb", (50, 10, 150, 50), "text", text="B")], t0=0, t1=2)
sc.duration = 2
sc.qa(duration=2, max_onscreen_words=12)
expect(any("text overlap" in m for m in errors(sc)), "overlapping text is flagged")

# 9. clean built-in objects pass static checks
sc = Scene(1280, 720)
place(sc, "box", "object", box3d, w=220, h=200, x=50, y=50, t0=0, t1=5, label="Core Router")
place(sc, "rack", "object", server_rack, w=120, h=300, x=400, y=50, t0=0, t1=5, units=8)
sc.duration = 5
sc.qa(duration=5, max_onscreen_words=12)
expect(not errors(sc), "built-in box3d and server_rack pass QA")

print()
if FAILS:
    print(f"{len(FAILS)} test(s) FAILED")
    sys.exit(1)
print("all QA tests passed")
