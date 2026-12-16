"""Style presets. A style is chosen by name in the prompt (for example "night-tactical") and
loaded from styles/<name>.json at the skill root. Objects read colours from style['c']."""
import json
import os

STYLE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "styles")


def list_styles():
    return sorted(f[:-5] for f in os.listdir(STYLE_DIR) if f.endswith(".json"))


def load_style(name: str) -> dict:
    path = os.path.join(STYLE_DIR, name + ".json")
    if not os.path.exists(path):
        raise ValueError(f"unknown style '{name}'. Available: {list_styles()}")
    with open(path, encoding="utf-8") as fh:
        st = json.load(fh)
    ratio = st["max_line_ratio"]
    st["max_line_px"] = lambda h, r=ratio: r * h
    st["name"] = name
    return st
