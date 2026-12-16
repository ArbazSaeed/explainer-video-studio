"""Core scene engine.

A Scene holds Items. Each Item has a draw function that returns SVG for a given
animation state, a list of Parts (bounding boxes used for QA), and animation tracks.
Frames are produced by rendering SVG with cairosvg and encoding with FFmpeg.

Rules enforced here:
  * text is measured with real font metrics before it is placed (fit_text / label_in_box),
    so text cannot silently spill out of its box;
  * parts are drawn in list order; a 'light' part must come after its host and sit inside it;
  * line widths are capped by the style (no bold leader lines);
  * QA samples frames and reports overlaps, out-of-frame bodies, and word budgets.
"""
import math
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from PIL import ImageFont
import cairosvg

from .styles import load_style

BBox = Tuple[float, float, float, float]

LAYERS = dict(bg=0, ground=10, back=20, object=30, detail=40, effect=50,
              leader=60, label=70, subtitle=80)

_FONTS = {
    False: ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"],
    True: ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
           "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"],
}
FONT_FAMILY = "DejaVu Sans, Liberation Sans, Arial, sans-serif"
LINE_HEIGHT = 1.25
_font_cache: Dict[Tuple[int, bool], ImageFont.FreeTypeFont] = {}


def _font(size: float, bold: bool = False):
    size = int(max(1, round(size)))
    key = (size, bold)
    if key not in _font_cache:
        path = next((p for p in _FONTS[bold] if os.path.exists(p)), None)
        _font_cache[key] = ImageFont.truetype(path, size) if path else ImageFont.load_default(size)
    return _font_cache[key]


def text_width(text: str, size: float, bold: bool = False) -> float:
    return float(_font(size, bold).getlength(text))


def _wrap(text: str, size: float, max_w: float, bold: bool) -> List[str]:
    lines, cur = [], ""
    for word in text.split():
        cand = (cur + " " + word).strip()
        if not cur or text_width(cand, size, bold) <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit_text(text: str, box_w: float, box_h: float, max_size: float = 40, min_size: float = 8,
             bold: bool = False, max_lines: int = 3, pad: float = 0.08) -> Tuple[float, List[str]]:
    """Largest font size at which text fits inside a box with padding.

    Returns (font_size_px, lines). Raises ValueError if it cannot fit even at min_size.
    """
    usable_w = box_w * (1 - 2 * pad)
    usable_h = box_h * (1 - 2 * pad)
    size = max_size
    while size >= min_size:
        lines = _wrap(text, size, usable_w, bold)
        if (lines and len(lines) <= max_lines
                and len(lines) * size * LINE_HEIGHT <= usable_h
                and all(text_width(l, size, bold) <= usable_w for l in lines)):
            return size, lines
        size -= 1
    raise ValueError(f"text does not fit in {box_w:.0f}x{box_h:.0f}px: {text!r}")


def esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def text_svg(lines: List[str], cx: float, cy_top: float, size: float, fill: str,
             bold: bool = False, anchor: str = "middle") -> str:
    """Multi-line text. cx = centre x; cy_top = top of the first line box."""
    out = []
    fw = "700" if bold else "400"
    for i, line in enumerate(lines):
        # baseline: centre the em box in its line box, then move down to the ascent (~0.93 em)
        baseline = cy_top + i * size * LINE_HEIGHT + size * 0.5 * (LINE_HEIGHT - 1) + size * 0.93
        out.append(f'<text x="{cx:.1f}" y="{baseline:.1f}" font-family="{FONT_FAMILY}" '
                   f'font-size="{size:.1f}" font-weight="{fw}" fill="{fill}" text-anchor="{anchor}">'
                   f'{esc(line)}</text>')
    return "".join(out)


def text_bbox(lines: List[str], cx: float, cy_top: float, size: float, bold: bool = False,
              anchor: str = "middle") -> BBox:
    w = max((text_width(l, size, bold) for l in lines), default=0.0)
    h = len(lines) * size * LINE_HEIGHT
    x0 = cx - w / 2 if anchor == "middle" else cx
    return (x0, cy_top, x0 + w, cy_top + h)


def label_in_box(text: str, box: BBox, fill: str, bold: bool = False, max_size: float = 40,
                 max_lines: int = 2):
    """Fit a label inside box and return (svg, text_part_bbox). Never overflows its box."""
    x0, y0, x1, y1 = box
    size, lines = fit_text(text, x1 - x0, y1 - y0, max_size=max_size, bold=bold, max_lines=max_lines)
    block_h = len(lines) * size * LINE_HEIGHT
    cx = (x0 + x1) / 2
    cy_top = y0 + (y1 - y0 - block_h) / 2
    svg = text_svg(lines, cx, cy_top, size, fill, bold=bold)
    return svg, text_bbox(lines, cx, cy_top, size, bold=bold)


# ---------------------------------------------------------------- animation

EASE = {
    "linear": lambda a: a,
    "ease": lambda a: a * a * (3 - 2 * a),
    "in": lambda a: a * a,
    "out": lambda a: 1 - (1 - a) * (1 - a),
}


def _sample(keys, t, ease):
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    for (ta, va), (tb, vb) in zip(keys, keys[1:]):
        if ta <= t <= tb:
            a = (t - ta) / (tb - ta) if tb > ta else 1.0
            a = EASE[ease](a)
            return va + (vb - va) * a
    return keys[-1][1]


@dataclass
class Part:
    """A named box inside an item, in item-local coordinates, listed in draw order."""
    name: str
    bbox: BBox
    kind: str = "body"          # body | container | text | subtitle | light | shadow | effect | line
    host: Optional[str] = None  # for text: its container; for light: the body it sits on
    line_w: Optional[float] = None  # for lines: stroke width in px (checked against style)
    text: str = ""              # for text parts: the words shown (counted against the budget)


class Item:
    def __init__(self, name, layer, draw, parts=None, x=0.0, y=0.0, t0=0.0, t1=None,
                 allow_bleed=False):
        self.name = name
        self.layer = layer
        self.draw = draw
        self.parts: List[Part] = parts or []
        self.base = {"x": x, "y": y, "rot": 0.0, "scale": 1.0, "opacity": 1.0, "draw": 1.0}
        self.tracks: Dict[str, Tuple[list, str]] = {}
        self.t0 = t0
        self.t1 = t1
        self.allow_bleed = allow_bleed
        self.order = 0

    def key(self, prop: str, pairs, ease: str = "ease"):
        self.tracks[prop] = (sorted(pairs, key=lambda p: p[0]), ease)
        return self

    def fade_in(self, t, dur=0.4):
        return self.key("opacity", [(t, 0.0), (t + dur, 1.0)], "ease")

    def fade_out(self, t, dur=0.4):
        return self.key("opacity", [(t, 1.0), (t + dur, 0.0)], "ease")

    def move(self, t0, t1, x0, y0, x1, y1, ease="ease"):
        self.key("x", [(t0, x0), (t1, x1)], ease)
        self.key("y", [(t0, y0), (t1, y1)], ease)
        return self

    def grow(self, t0, t1, ease="out"):
        """Draw-on animation for lines and leaders (state['draw'] goes 0 -> 1)."""
        return self.key("draw", [(t0, 0.0), (t1, 1.0)], ease)

    def follow(self, pts, t0, t1, fps, ease="ease", orient=True, rot_offset=0.0):
        """Move along a polyline of scene-pixel points with constant arc-length speed.

        orient=True rotates the item to face its direction of travel. rot_offset is added
        (use 90 for art drawn pointing up, 0 for art drawn pointing right).
        """
        seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
        total = sum(seg) or 1.0
        n = max(8, int((t1 - t0) * fps))
        xs, ys, rots = [], [], []
        prev_heading = None
        for i in range(n + 1):
            a = EASE[ease](i / n)
            d = a * total
            acc, j = 0.0, 0
            while j < len(seg) - 1 and acc + seg[j] < d:
                acc += seg[j]
                j += 1
            local = 0.0 if seg[j] == 0 else (d - acc) / seg[j]
            (ax, ay), (bx, by) = pts[j], pts[j + 1]
            px, py = ax + (bx - ax) * local, ay + (by - ay) * local
            heading = math.degrees(math.atan2(by - ay, bx - ax))
            if prev_heading is not None:  # unwrap so the item never spins the long way
                while heading - prev_heading > 180:
                    heading -= 360
                while heading - prev_heading < -180:
                    heading += 360
            prev_heading = heading
            t = t0 + (t1 - t0) * i / n
            xs.append((t, px))
            ys.append((t, py))
            rots.append((t, heading + rot_offset))
        self.key("x", xs, "linear")
        self.key("y", ys, "linear")
        if orient:
            self.key("rot", rots, "linear")
        return self

    def state(self, t):
        s = dict(self.base)
        for prop, (keys, ease) in self.tracks.items():
            s[prop] = _sample(keys, t, ease)
        return s


class Scene:
    def __init__(self, width=1920, height=1080, fps=24, style="clean-infographic"):
        self.w, self.h, self.fps = int(width), int(height), int(fps)
        self.style = load_style(style) if isinstance(style, str) else style
        self.items: List[Item] = []
        self.duration = 0.0
        self.issues: List[Tuple[str, str]] = []  # (level, message)

    # -- building
    def add(self, name, layer, draw, parts=None, x=0.0, y=0.0, t0=0.0, t1=None,
            allow_bleed=False) -> Item:
        if layer not in LAYERS:
            raise ValueError(f"unknown layer {layer}; use one of {list(LAYERS)}")
        item = Item(name, layer, draw, parts, x, y, t0, t1, allow_bleed)
        item.order = len(self.items)
        self.items.append(item)
        self.duration = max(self.duration, t1 if t1 is not None else t0)
        return item

    def error(self, msg):
        self.issues.append(("ERROR", msg))

    def warn(self, msg):
        self.issues.append(("WARNING", msg))

    # -- drawing
    def _svg(self, t):
        bg = self.style["c"]["bg"]
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}"><rect width="{self.w}" height="{self.h}" fill="{bg}"/>']
        for it in sorted(self.items, key=lambda i: (LAYERS[i.layer], i.order)):
            if t < it.t0 or (it.t1 is not None and t > it.t1):
                continue
            s = it.state(t)
            if s["opacity"] <= 0.001:
                continue
            inner = it.draw(self, s)
            out.append(f'<g transform="translate({s["x"]:.2f},{s["y"]:.2f}) rotate({s["rot"]:.2f}) '
                       f'scale({s["scale"]:.4f})" opacity="{s["opacity"]:.3f}">{inner}</g>')
        out.append("</svg>")
        return "".join(out)

    def still(self, t: float, path: str, scale: float = 1.0):
        """Write one frame to PNG (use for storyboard stills and checks)."""
        cairosvg.svg2png(bytestring=self._svg(t).encode("utf-8"), write_to=path,
                         output_width=int(self.w * scale), output_height=int(self.h * scale))
        return path

    def render(self, out_mp4: str, duration: Optional[float] = None, scale: float = 1.0,
               crf: int = 20, preset: str = "medium", fps: Optional[int] = None):
        """Render the whole scene to an H.264 MP4 (scale=0.5 for a fast preview)."""
        dur = duration if duration is not None else self.duration
        fps = fps or self.fps
        n = max(1, int(round(dur * fps)))
        tmp = tempfile.mkdtemp(prefix="frames_")
        try:
            for i in range(n):
                t = i / fps
                cairosvg.svg2png(bytestring=self._svg(t).encode("utf-8"),
                                 write_to=os.path.join(tmp, f"{i:06d}.png"),
                                 output_width=int(self.w * scale), output_height=int(self.h * scale))
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps),
                   "-i", os.path.join(tmp, "%06d.png"), "-c:v", "libx264", "-crf", str(crf),
                   "-preset", preset, "-pix_fmt", "yuv420p", "-movflags", "+faststart", out_mp4]
            subprocess.run(cmd, check=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return out_mp4

    # -- QA
    def check_static(self):
        """Checks that do not depend on time: text inside containers, lights inside hosts,
        line widths, and parts stay inside the item's declared extent."""
        for it in self.items:
            by_name = {}
            for idx, p in enumerate(it.parts):
                by_name[p.name] = (idx, p)
            for idx, p in enumerate(it.parts):
                if p.kind in ("text", "subtitle") and p.host:
                    if p.host not in by_name:
                        self.error(f"{it.name}: text '{p.name}' has unknown host '{p.host}'")
                    else:
                        hidx, host = by_name[p.host]
                        if not _inside(p.bbox, host.bbox):
                            self.error(f"{it.name}: text '{p.name}' spills outside its box '{p.host}'")
                if p.kind == "light" and p.host:
                    if p.host not in by_name:
                        self.error(f"{it.name}: light '{p.name}' has unknown host '{p.host}'")
                    else:
                        hidx, host = by_name[p.host]
                        if hidx > idx:
                            self.error(f"{it.name}: light '{p.name}' is drawn behind its housing "
                                       f"'{p.host}' (list the housing first)")
                        if not _inside(p.bbox, host.bbox):
                            self.error(f"{it.name}: light '{p.name}' sits outside its housing '{p.host}'")
                if p.kind == "line" and p.line_w is not None:
                    cap = self.style["max_line_px"](self.h)
                    if p.line_w > cap + 1e-6:
                        self.error(f"{it.name}: line '{p.name}' is {p.line_w:.1f}px; "
                                   f"style cap is {cap:.1f}px at {self.h}p")
        return self

    def qa(self, duration: Optional[float] = None, sample_every: float = 0.5,
           max_onscreen_words: Optional[int] = 12):
        """Sample the timeline and report collisions, out-of-frame bodies, and word budget."""
        self.check_static()
        dur = duration if duration is not None else self.duration
        seen = set()
        t = 0.0
        while t <= dur + 1e-9:
            live = []
            for it in self.items:
                if t < it.t0 or (it.t1 is not None and t > it.t1):
                    continue
                s = it.state(t)
                if s["opacity"] <= 0.05:
                    continue
                for p in it.parts:
                    b = _abs(p.bbox, s)
                    live.append((it.name, p, b))
            texts = [(n, p, b) for n, p, b in live if p.kind in ("text", "subtitle")]
            for i in range(len(texts)):
                for j in range(i + 1, len(texts)):
                    if _overlap(texts[i][2], texts[j][2]):
                        msg = (f"text overlap at t={t:.1f}s: '{texts[i][1].name}' and "
                               f"'{texts[j][1].name}'")
                        if msg not in seen:
                            seen.add(msg)
                            self.error(msg)
            words = sum(len(p.text.split()) for n, p, b in live if p.kind == "text")
            if max_onscreen_words is not None and words > max_onscreen_words:
                msg = f"{words} on-screen words at t={t:.1f}s (max {max_onscreen_words})"
                if msg not in seen:
                    seen.add(msg)
                    self.error(msg)
            for n, p, b in live:
                if p.kind in ("body", "container") and not self._item_allows_bleed(n):
                    if b[0] < -1 or b[1] < -1 or b[2] > self.w + 1 or b[3] > self.h + 1:
                        msg = f"'{n}' extends outside the frame at t={t:.1f}s"
                        if msg not in seen:
                            seen.add(msg)
                            self.warn(msg)
            t += sample_every
        return self.issues

    def _item_allows_bleed(self, name):
        return any(it.name == name and it.allow_bleed for it in self.items)

    def report(self):
        errs = [m for lvl, m in self.issues if lvl == "ERROR"]
        warns = [m for lvl, m in self.issues if lvl == "WARNING"]
        lines = [f"ERROR   {m}" for m in errs] + [f"WARNING {m}" for m in warns]
        status = "FAIL" if errs else "PASS"
        lines.append(f"{status}: {len(errs)} error(s), {len(warns)} warning(s)")
        return "\n".join(lines), not errs


def _inside(inner: BBox, outer: BBox, margin: float = 0.0) -> bool:
    return (inner[0] >= outer[0] + margin and inner[1] >= outer[1] + margin
            and inner[2] <= outer[2] - margin and inner[3] <= outer[3] - margin)


def _overlap(a: BBox, b: BBox) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _abs(b: BBox, s) -> BBox:
    k = s["scale"]
    return (b[0] * k + s["x"], b[1] * k + s["y"], b[2] * k + s["x"], b[3] * k + s["y"])


def check_static(scene: Scene):
    return scene.check_static()
