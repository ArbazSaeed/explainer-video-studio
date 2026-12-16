"""Object library. Every builder has the signature

    builder(style, w, h, progress=1.0, **kw) -> (svg_fragment, parts)

Coordinates are local to the object (origin top-left, box 0..w x 0..h). Parts are returned in
DRAW ORDER: a housing comes before the lights and labels that sit on it, and shadows come first.
Use place() to add an object to a Scene.
"""
import itertools
import math

from .core import Part, label_in_box, text_svg, text_bbox, fit_text, LINE_HEIGHT, FONT_FAMILY, esc

_ids = itertools.count()


def _uid():
    return f"s{next(_ids)}"


def mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(a[i] + (b[i] - a[i]) * t):02x}" for i in range(3))


def shade(c, k):
    """k > 0 lightens toward white, k < 0 darkens toward black."""
    return mix(c, "#ffffff", k) if k >= 0 else mix(c, "#000000", -k)


def _grad(c1, c2, vertical=True):
    gid = _uid()
    x2, y2 = (0, 1) if vertical else (1, 0)
    defs = (f'<linearGradient id="{gid}" x1="0" y1="0" x2="{x2}" y2="{y2}">'
            f'<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>')
    return f"url(#{gid})", defs


def _shadow(style, x0, y1, x1, h_ratio=0.04):
    cy = y1 + 2
    rx = (x1 - x0) * 0.55
    return (f'<ellipse cx="{(x0 + x1) / 2:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{max(3, (x1 - x0) * 0.03):.1f}" '
            f'fill="#000" opacity="{style["shadow_opacity"]}"/>'), (x0 - rx * 0.2, cy - 3, x1 + rx * 0.2, cy + 3)


def _off(parts, dx, dy, prefix=""):
    out = []
    for p in parts:
        x0, y0, x1, y1 = p.bbox
        out.append(Part(prefix + p.name, (x0 + dx, y0 + dy, x1 + dx, y1 + dy), p.kind,
                        (prefix + p.host) if p.host else None, p.line_w, p.text))
    return out


def _text_part(name, text, box, fill, host, style, bold=None, max_size=40, max_lines=2):
    svg, bb = label_in_box(text, box, fill, bold=style["font_bold"] if bold is None else bold,
                           max_size=max_size, max_lines=max_lines)
    return svg, Part(name, bb, "text", host, text=text)


# ------------------------------------------------------------------ data centre

def server_rack(style, w, h, progress=1.0, units=10, name="rack"):
    c = style["c"]
    body, dark = c["body_dark"], shade(c["body_dark"], -0.35)
    g_fill, g_def = _grad(shade(c["body"], 0.05), shade(c["body_dark"], -0.1))
    parts = []
    shadow, sb = _shadow(style, 0, h, w)
    parts.append(Part("shadow", sb, "shadow"))
    svg = [f"<defs>{g_def}</defs>", shadow]
    svg.append(f'<rect x="0" y="0" width="{w}" height="{h}" rx="{w * 0.04:.1f}" fill="{g_fill}" '
               f'stroke="{dark}" stroke-width="{max(1, w * 0.01):.1f}"/>')
    parts.append(Part("housing", (0, 0, w, h), "container"))
    rail = w * 0.06
    svg.append(f'<rect x="0" y="0" width="{rail:.1f}" height="{h}" fill="{dark}"/>')
    svg.append(f'<rect x="{w - rail:.1f}" y="0" width="{rail:.1f}" height="{h}" fill="{dark}"/>')
    pad = h * 0.025
    uh = (h - pad * (units + 1)) / units
    for i in range(units):
        uy = pad + i * (uh + pad)
        ux, uw = rail + w * 0.03, w - 2 * rail - w * 0.06
        svg.append(f'<rect x="{ux:.1f}" y="{uy:.1f}" width="{uw:.1f}" height="{uh:.1f}" rx="2" '
                   f'fill="{shade(c["body_light"], -0.2)}" stroke="{dark}" stroke-width="0.8"/>')
        bay_w = uw * 0.55
        svg.append(f'<rect x="{ux + uw * 0.06:.1f}" y="{uy + uh * 0.2:.1f}" width="{bay_w:.1f}" '
                   f'height="{uh * 0.6:.1f}" rx="1.5" fill="{dark}"/>')
        svg.append(f'<rect x="{ux + uw * 0.68:.1f}" y="{uy + uh * 0.42:.1f}" width="{uw * 0.25:.1f}" '
                   f'height="{uh * 0.16:.1f}" fill="{shade(c["body_light"], 0.1)}"/>')
        parts.append(Part(f"{name}_unit{i}", (ux, uy, ux + uw, uy + uh), "body"))
        for k, cx in enumerate((ux + uw * 0.87, ux + uw * 0.8)):
            led_r = max(1.6, uh * 0.1)
            on = c["led_on"] if (i + k) % 3 else c["led_off"]
            svg.append(f'<circle cx="{cx:.1f}" cy="{uy + uh * 0.5:.1f}" r="{led_r:.1f}" fill="{on}"/>')
            parts.append(Part(f"{name}_led{i}_{k}", (cx - led_r, uy + uh * 0.5 - led_r,
                                                     cx + led_r, uy + uh * 0.5 + led_r), "light", "housing"))
    return "".join(svg), parts


def data_hall(style, w, h, progress=1.0, racks=5):
    c = style["c"]
    parts, svg = [], []
    wall_h = h * 0.62
    svg.append(f'<rect x="0" y="0" width="{w}" height="{wall_h:.1f}" fill="{shade(c["bg"], 0.06)}"/>')
    duct_y = wall_h * 0.25
    svg.append(f'<rect x="0" y="{duct_y:.1f}" width="{w}" height="{wall_h * 0.08:.1f}" fill="{c["body_light"]}" opacity="0.6"/>')
    svg.append(f'<rect x="0" y="{wall_h:.1f}" width="{w}" height="{h - wall_h:.1f}" fill="{c["land"]}"/>')
    parts.append(Part("floor", (0, wall_h, w, h), "body"))
    slot = w / (racks + 1)
    rw, rh = slot * 0.72, h * 0.62
    for i in range(racks):
        rx = slot * 0.5 + i * slot + (slot - rw) / 2
        ry = h - rh - h * 0.04
        frag, rparts = server_rack(style, rw, rh, name=f"r{i}")
        svg.append(f'<g transform="translate({rx:.1f},{ry:.1f})">{frag}</g>')
        parts += _off(rparts, rx, ry, f"r{i}_")
    return "".join(svg), parts


# ------------------------------------------------------------------ networking and devices

def router(style, w, h, progress=1.0):
    c = style["c"]
    body_y, body_h = h * 0.42, h * 0.5
    g_fill, g_def = _grad(shade(c["body_light"], 0.1), c["body_dark"])
    dark = shade(c["body_dark"], -0.4)
    parts, svg = [], [f"<defs>{g_def}</defs>"]
    sh, sb = _shadow(style, 0, body_y + body_h, w)
    svg.append(sh)
    parts.append(Part("shadow", sb, "shadow"))
    svg.append(f'<rect x="0" y="{body_y:.1f}" width="{w}" height="{body_h:.1f}" rx="{body_h * 0.22:.1f}" '
               f'fill="{g_fill}" stroke="{dark}" stroke-width="1.2"/>')
    parts.append(Part("body", (0, body_y, w, body_y + body_h), "container"))
    for i in range(7):
        vx = w * 0.12 + i * (w * 0.76 / 6)
        svg.append(f'<rect x="{vx:.1f}" y="{body_y + body_h * 0.12:.1f}" width="{w * 0.03:.1f}" '
                   f'height="{body_h * 0.12:.1f}" rx="1" fill="{dark}"/>')
    for ax in (w * 0.22, w * 0.78):
        tip_x = ax + (w * 0.1 if ax > w / 2 else -w * 0.1)
        svg.append(f'<line x1="{ax:.1f}" y1="{body_y:.1f}" x2="{tip_x:.1f}" y2="{h * 0.05:.1f}" '
                   f'stroke="{c["body_light"]}" stroke-width="{max(2, w * 0.025):.1f}" stroke-linecap="round"/>')
        svg.append(f'<circle cx="{(ax + tip_x) / 2:.1f}" cy="{(body_y + h * 0.05) / 2:.1f}" r="{w * 0.018:.1f}" fill="{c["body_light"]}"/>')
        parts.append(Part(f"antenna{ax:.0f}", (min(ax, tip_x) - 2, h * 0.05, max(ax, tip_x) + 2, body_y), "body"))
    for k in range(5):
        lx = w * 0.2 + k * (w * 0.6 / 4)
        ly = body_y + body_h * 0.72
        r = max(1.5, body_h * 0.07)
        on = c["led_on"] if k % 2 == 0 else c["led_off"]
        svg.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="{r:.1f}" fill="{on}"/>')
        parts.append(Part(f"led{k}", (lx - r, ly - r, lx + r, ly + r), "light", "body"))
    return "".join(svg), parts


def phone(style, w, h, progress=1.0, tiles=("Maps", "Mail", "Photos", "Music"), time_text="9:41"):
    c = style["c"]
    parts, svg = [], []
    frame = w * 0.05
    svg.append(f'<rect x="0" y="0" width="{w}" height="{h}" rx="{w * 0.14:.1f}" fill="{shade(c["body_dark"], -0.2)}"/>')
    parts.append(Part("body", (0, 0, w, h), "container"))
    sx0, sy0, sx1, sy1 = frame, frame, w - frame, h - frame
    svg.append(f'<rect x="{sx0:.1f}" y="{sy0:.1f}" width="{sx1 - sx0:.1f}" height="{sy1 - sy0:.1f}" '
               f'rx="{w * 0.1:.1f}" fill="{c["bg"]}"/>')
    parts.append(Part("screen", (sx0, sy0, sx1, sy1), "container", "body"))
    svg.append(f'<rect x="{w / 2 - w * 0.12:.1f}" y="{sy0 + h * 0.012:.1f}" width="{w * 0.24:.1f}" '
               f'height="{h * 0.02:.1f}" rx="{h * 0.01:.1f}" fill="#000"/>')
    bar = (sx0 + w * 0.05, sy0 + h * 0.02, sx1 - w * 0.05, sy0 + h * 0.02 + h * 0.05)
    s, p = _text_part("statusbar", time_text, bar, c["ink"], "screen", style, max_size=h * 0.03, max_lines=1)
    svg.append(s)
    parts.append(p)
    grid_top = sy0 + h * 0.11
    cols, rows = 2, 2
    gap = w * 0.05
    tw = (sx1 - sx0 - gap * (cols + 1)) / cols
    th = (sy1 - grid_top - gap * (rows + 1)) / rows
    for i, name in enumerate(tiles[: cols * rows]):
        r, col = divmod(i, cols)
        tx = sx0 + gap + col * (tw + gap)
        ty = grid_top + gap + r * (th + gap)
        svg.append(f'<rect x="{tx:.1f}" y="{ty:.1f}" width="{tw:.1f}" height="{th:.1f}" rx="{tw * 0.2:.1f}" '
                   f'fill="{shade(c["accent"], -0.15) if i % 2 else c["accent"]}"/>')
        parts.append(Part(f"tile{i}", (tx, ty, tx + tw, ty + th), "container", "screen"))
        box = (tx + tw * 0.08, ty + th * 0.55, tx + tw * 0.92, ty + th * 0.9)
        s, p = _text_part(f"tile{i}_label", name, box, "#ffffff", f"tile{i}", style,
                          max_size=th * 0.2, max_lines=1)
        svg.append(s)
        parts.append(p)
    return "".join(svg), parts


def box3d(style, w, h, progress=1.0, label="Label", depth=0.18):
    c = style["c"]
    d = min(w, h) * depth
    front = (0, d, w - d, h)
    top = [(0, d), (d, 0), (w, 0), (w - d, d)]
    side = [(w - d, d), (w, 0), (w, h - d), (w - d, h)]
    f = lambda pts: " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    svg = [
        f'<polygon points="{f(side)}" fill="{shade(c["body"], -0.25)}" stroke="{shade(c["body_dark"], -0.4)}" stroke-width="1.2"/>',
        f'<polygon points="{f(top)}" fill="{shade(c["body"], 0.2)}" stroke="{shade(c["body_dark"], -0.4)}" stroke-width="1.2"/>',
        f'<rect x="{front[0]}" y="{front[1]}" width="{front[2]}" height="{front[3] - front[1]:.1f}" '
        f'fill="{c["body"]}" stroke="{shade(c["body_dark"], -0.4)}" stroke-width="1.2"/>',
    ]
    shadow, sb = _shadow(style, 0, h, w)
    parts = [Part("shadow", sb, "shadow"),
             Part("top", (0, 0, w, d * 2), "body"),
             Part("side", (w - d, 0, w, h), "body"),
             Part("front", front, "container")]
    s, p = _text_part("front_label", label, (front[0] + 6, front[1] + 6, front[2] - 6, front[3] - 6),
                      c["ink"], "front", style, max_size=min(w, h) * 0.22, max_lines=2)
    svg.append(s)
    parts.append(p)
    return shadow + "".join(svg), parts


def _flame(c, cx, top, width, length):
    return (f'<path d="M {cx - width / 2:.1f} {top:.1f} Q {cx:.1f} {top + length * 1.4:.1f} {cx + width / 2:.1f} {top:.1f} Z" '
            f'fill="{c["flame"]}" opacity="0.9"/>')


def rocket(style, w, h, progress=1.0, flame=True):
    """Upright rocket (nose at top). Rotate the item by heading + 90 degrees to fly along a path."""
    c = style["c"]
    cx = w / 2
    parts, svg = [], []
    if flame:
        svg.append(_flame(c, cx, h * 0.9, w * 0.5, h * 0.25 * progress))
        parts.append(Part("exhaust", (cx - w * 0.3, h * 0.9, cx + w * 0.3, h * 1.15), "effect"))
    body = (f"M {cx:.1f} 0 C {w * 0.85:.1f} {h * 0.12:.1f} {w * 0.9:.1f} {h * 0.7:.1f} {w * 0.8:.1f} {h * 0.9:.1f} "
            f"L {w * 0.2:.1f} {h * 0.9:.1f} C {w * 0.1:.1f} {h * 0.7:.1f} {w * 0.15:.1f} {h * 0.12:.1f} {cx:.1f} 0 Z")
    svg.append(f'<path d="{body}" fill="{c["ink"]}" stroke="{c["body_dark"]}" stroke-width="1.2"/>')
    parts.append(Part("body", (w * 0.1, 0, w * 0.9, h * 0.9), "container"))
    svg.append(f'<path d="M {w * 0.12:.1f} {h * 0.62:.1f} L 0 {h * 0.95:.1f} L {w * 0.2:.1f} {h * 0.9:.1f} Z" fill="{c["alert"]}"/>')
    svg.append(f'<path d="M {w * 0.88:.1f} {h * 0.62:.1f} L {w:.1f} {h * 0.95:.1f} L {w * 0.8:.1f} {h * 0.9:.1f} Z" fill="{c["alert"]}"/>')
    svg.append(f'<circle cx="{cx:.1f}" cy="{h * 0.4:.1f}" r="{w * 0.12:.1f}" fill="{c["accent"]}" stroke="{c["body_dark"]}" stroke-width="1.5"/>')
    parts.append(Part("window", (cx - w * 0.12, h * 0.28, cx + w * 0.12, h * 0.52), "detail", "body"))
    return "".join(svg), parts


def missile(style, w, h, progress=1.0, flame=True):
    """Slim missile pointing up. Rotate by heading + 90 degrees to fly along a path."""
    c = style["c"]
    cx = w / 2
    parts, svg = [], []
    if flame:
        svg.append(_flame(c, cx, h * 0.92, w * 0.45, h * 0.18 * progress))
        parts.append(Part("exhaust", (cx - w * 0.25, h * 0.92, cx + w * 0.25, h * 1.1), "effect"))
    svg.append(f'<rect x="{w * 0.3:.1f}" y="{h * 0.18:.1f}" width="{w * 0.4:.1f}" height="{h * 0.72:.1f}" '
               f'rx="{w * 0.1:.1f}" fill="{c["body_light"]}" stroke="{c["body_dark"]}" stroke-width="1"/>')
    svg.append(f'<path d="M {cx:.1f} 0 L {w * 0.3:.1f} {h * 0.18:.1f} L {w * 0.7:.1f} {h * 0.18:.1f} Z" fill="{c["alert"]}"/>')
    parts.append(Part("body", (w * 0.3, 0, w * 0.7, h * 0.9), "container"))
    for fx in (w * 0.2, w * 0.8):
        svg.append(f'<path d="M {cx:.1f} {h * 0.7:.1f} L {fx:.1f} {h * 0.92:.1f} L {cx:.1f} {h * 0.9:.1f} Z" fill="{c["body_dark"]}"/>')
    return "".join(svg), parts


def jet(style, w, h, progress=1.0):
    """Side-view jet pointing right. Rotate by heading degrees to fly along a path."""
    c = style["c"]
    parts, svg = [], []
    fus = (f"M {w:.1f} {h * 0.5:.1f} C {w * 0.92:.1f} {h * 0.38:.1f} {w * 0.8:.1f} {h * 0.36:.1f} {w * 0.6:.1f} {h * 0.38:.1f} "
           f"L {w * 0.18:.1f} {h * 0.4:.1f} L 0 {h * 0.24:.1f} L {w * 0.04:.1f} {h * 0.5:.1f} L 0 {h * 0.76:.1f} "
           f"L {w * 0.18:.1f} {h * 0.6:.1f} L {w * 0.6:.1f} {h * 0.62:.1f} C {w * 0.8:.1f} {h * 0.64:.1f} {w * 0.92:.1f} {h * 0.62:.1f} {w:.1f} {h * 0.5:.1f} Z")
    svg.append(f'<path d="{fus}" fill="{c["ink"]}" stroke="{c["body_dark"]}" stroke-width="1.2"/>')
    parts.append(Part("fuselage", (0, 0, w, h), "container"))
    svg.append(f'<path d="M {w * 0.5:.1f} {h * 0.5:.1f} L {w * 0.3:.1f} {h * 0.98:.1f} L {w * 0.42:.1f} {h * 0.98:.1f} L {w * 0.66:.1f} {h * 0.5:.1f} Z" fill="{c["body_light"]}"/>')
    svg.append(f'<ellipse cx="{w * 0.45:.1f}" cy="{h * 0.58:.1f}" rx="{w * 0.08:.1f}" ry="{h * 0.06:.1f}" fill="{c["body_dark"]}"/>')
    svg.append(f'<path d="M {w * 0.25:.1f} {h * 0.38:.1f} L {w * 0.14:.1f} {h * 0.02:.1f} L {w * 0.3:.1f} {h * 0.02:.1f} L {w * 0.4:.1f} {h * 0.38:.1f} Z" fill="{c["body_light"]}"/>')
    svg.append(f'<path d="M {w * 0.93:.1f} {h * 0.46:.1f} Q {w * 0.88:.1f} {h * 0.42:.1f} {w * 0.8:.1f} {h * 0.44:.1f} L {w * 0.8:.1f} {h * 0.48:.1f} Z" fill="{c["glass"]}"/>')
    parts.append(Part("cockpit", (w * 0.8, h * 0.42, w * 0.95, h * 0.48), "detail", "fuselage"))
    return "".join(svg), parts


def ship(style, w, h, progress=1.0):
    c = style["c"]
    parts, svg = [], []
    hull = (f"M 0 {h * 0.5:.1f} L {w * 0.92:.1f} {h * 0.5:.1f} L {w:.1f} {h * 0.62:.1f} "
            f"L {w * 0.9:.1f} {h * 0.82:.1f} L {w * 0.08:.1f} {h * 0.82:.1f} Z")
    svg.append(f'<path d="{hull}" fill="{c["body_dark"]}" stroke="{c["ink"]}" stroke-width="1.2"/>')
    parts.append(Part("hull", (0, h * 0.5, w, h * 0.82), "container"))
    svg.append(f'<rect x="{w * 0.1:.1f}" y="{h * 0.36:.1f}" width="{w * 0.7:.1f}" height="{h * 0.14:.1f}" fill="{c["body_light"]}"/>')
    svg.append(f'<rect x="{w * 0.5:.1f}" y="{h * 0.14:.1f}" width="{w * 0.2:.1f}" height="{h * 0.22:.1f}" fill="{c["body"]}"/>')
    svg.append(f'<rect x="{w * 0.56:.1f}" y="{h * 0.2:.1f}" width="{w * 0.08:.1f}" height="{h * 0.06:.1f}" fill="{c["glass"]}"/>')
    svg.append(f'<rect x="{w * 0.56:.1f}" y="0" width="{w * 0.07:.1f}" height="{h * 0.14:.1f}" fill="{c["alert"]}"/>')
    parts.append(Part("bridge", (w * 0.5, h * 0.14, w * 0.7, h * 0.36), "body", "hull"))
    parts.append(Part("funnel", (w * 0.56, 0, w * 0.63, h * 0.14), "body", "hull"))
    return "".join(svg), parts


def car(style, w, h, progress=1.0):
    c = style["c"]
    parts, svg = [], []
    body = (f"M {w * 0.02:.1f} {h * 0.7:.1f} L {w * 0.02:.1f} {h * 0.5:.1f} Q {w * 0.06:.1f} {h * 0.42:.1f} {w * 0.2:.1f} {h * 0.4:.1f} "
            f"L {w * 0.34:.1f} {h * 0.18:.1f} L {w * 0.66:.1f} {h * 0.18:.1f} L {w * 0.8:.1f} {h * 0.4:.1f} "
            f"L {w * 0.96:.1f} {h * 0.46:.1f} Q {w * 0.99:.1f} {h * 0.52:.1f} {w * 0.98:.1f} {h * 0.7:.1f} Z")
    svg.append(f'<path d="{body}" fill="{c["accent"]}" stroke="{c["ink"]}" stroke-width="1.2"/>')
    parts.append(Part("body", (0, h * 0.18, w, h * 0.7), "container"))
    svg.append(f'<path d="M {w * 0.37:.1f} {h * 0.24:.1f} L {w * 0.5:.1f} {h * 0.24:.1f} L {w * 0.5:.1f} {h * 0.4:.1f} L {w * 0.28:.1f} {h * 0.4:.1f} Z" fill="{c["glass"]}"/>')
    svg.append(f'<path d="M {w * 0.53:.1f} {h * 0.24:.1f} L {w * 0.64:.1f} {h * 0.24:.1f} L {w * 0.76:.1f} {h * 0.4:.1f} L {w * 0.53:.1f} {h * 0.4:.1f} Z" fill="{c["glass"]}"/>')
    for wx in (w * 0.22, w * 0.78):
        svg.append(f'<circle cx="{wx:.1f}" cy="{h * 0.72:.1f}" r="{h * 0.14:.1f}" fill="#111"/>')
        svg.append(f'<circle cx="{wx:.1f}" cy="{h * 0.72:.1f}" r="{h * 0.07:.1f}" fill="{c["body_light"]}"/>')
        parts.append(Part(f"wheel{wx:.0f}", (wx - h * 0.14, h * 0.58, wx + h * 0.14, h * 0.86), "body", "body"))
    svg.append(f'<circle cx="{w * 0.97:.1f}" cy="{h * 0.52:.1f}" r="{h * 0.04:.1f}" fill="{c["highlight"]}"/>')
    return "".join(svg), parts


def house(style, w, h, progress=1.0, lit_windows=2):
    c = style["c"]
    parts, svg = [], []
    sh, sb = _shadow(style, 0, h, w)
    svg.append(sh)
    parts.append(Part("shadow", sb, "shadow"))
    svg.append(f'<rect x="0" y="{h * 0.42:.1f}" width="{w}" height="{h * 0.58:.1f}" fill="{c["body_light"]}" stroke="{c["ink"]}" stroke-width="1"/>')
    parts.append(Part("walls", (0, h * 0.42, w, h), "container"))
    svg.append(f'<polygon points="{-w * 0.05:.1f},{h * 0.44:.1f} {w / 2:.1f},0 {w * 1.05:.1f},{h * 0.44:.1f}" fill="{c["alert"]}" stroke="{c["ink"]}" stroke-width="1"/>')
    for i in range(lit_windows):
        wx = w * (0.14 + i * 0.5)
        svg.append(f'<rect x="{wx:.1f}" y="{h * 0.52:.1f}" width="{w * 0.22:.1f}" height="{h * 0.18:.1f}" fill="{c["highlight"]}"/>')
        parts.append(Part(f"window{i}", (wx, h * 0.52, wx + w * 0.22, h * 0.7), "light", "walls"))
    svg.append(f'<rect x="{w * 0.42:.1f}" y="{h * 0.72:.1f}" width="{w * 0.16:.1f}" height="{h * 0.28:.1f}" fill="{c["body_dark"]}"/>')
    return "".join(svg), parts


def leader(style, w, h, progress=1.0, x0=0, y0=0, x1=0, y1=0, width=None, dot=True):
    """Thin pointer line from (x0,y0) to (x1,y1). progress draws it on. width defaults to 60%
    of the style's line cap so it stays fine. Coordinates are absolute scene pixels."""
    c = style["c"]
    cap = style["max_line_px"](h if h else 1080)
    lw = min(width if width is not None else cap * 0.6, cap)
    ex = x0 + (x1 - x0) * progress
    ey = y0 + (y1 - y0) * progress
    svg = [f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{c["highlight"]}" '
           f'stroke-width="{lw:.2f}" stroke-linecap="round"/>']
    parts = [Part("pointer", (min(x0, x1) - lw, min(y0, y1) - lw, max(x0, x1) + lw, max(y0, y1) + lw),
                  "line", line_w=lw)]
    if dot and progress >= 0.999:
        r = max(2.2, lw * 2.2)
        svg.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{r:.1f}" fill="{c["highlight"]}"/>')
        parts.append(Part("target_dot", (x1 - r, y1 - r, x1 + r, y1 + r), "body"))
    return "".join(svg), parts


def text_label(style, w, h, progress=1.0, text="", size=28, color=None, bold=None, anchor="middle"):
    """A free label at its item position. Size is in px. Text is measured, never clipped."""
    c = style["c"]
    bold = style["font_bold"] if bold is None else bold
    col = color or c["ink"]
    from .core import text_width
    words = text.split()
    tw = text_width(text, size, bold)
    box = (-tw / 2 - 4, -size, tw / 2 + 4, size * 0.3) if anchor == "middle" else (0, -size, tw + 4, size * 0.3)
    svg = text_svg([text], 0, -size * 0.8, size, col, bold=bold, anchor=anchor)
    x0 = box[0]
    part_box = (x0, -size * 0.8 - size * 0.05, x0 + tw + 4, -size * 0.8 + size * 1.25 + 2)
    return svg, [Part("label", part_box, "text", text=text)]


def subtitle(style, w, h, progress=1.0, text="", width=None):
    """Bottom subtitle, 3-4 words, no background box. Position the item at the lower third."""
    c = style["c"]
    size = max(24, h * 0.042)
    from .core import text_width
    tw = text_width(text, size, True)
    svg = text_svg([text], 0, 0, size, c["ink"], bold=True)
    return svg, [Part("subtitle", (-tw / 2 - 2, -size * 0.2, tw / 2 + 2, size * 1.1), "subtitle", text=text)]


# ------------------------------------------------------------------ placement

def place(scene, name, layer, builder, w=0, h=0, x=0.0, y=0.0, t0=0.0, t1=None,
          animated=False, allow_bleed=False, **kw):
    """Add a builder-made object to the scene. animated=True re-draws every frame with the
    item's 'draw' state (used for leaders and wipes)."""
    svg0, parts = builder(scene.style, w, h, progress=1.0, **kw)

    def draw(sc, s):
        if animated:
            return builder(sc.style, w, h, progress=s.get("draw", 1.0), **kw)[0]
        return svg0

    return scene.add(name, layer, draw, parts=parts, x=x, y=y, t0=t0, t1=t1, allow_bleed=allow_bleed)
