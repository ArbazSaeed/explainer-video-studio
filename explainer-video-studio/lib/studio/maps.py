"""Real-data maps: countries, rivers, cities, pointers and flight paths.

Data (all offline, all free):
  * countries: geopandas bundled Natural Earth 110m (naturalearth_lowres), needs geopandas 0.14.x
  * rivers, coastlines and international borders: basemap-data (rivers_*.dat, countries_*.dat)
  * cities: geonamescache (GeoNames cities, offline)
Sub-national provinces are only available where a free GeoJSON/shapefile is supplied; the
helper load_geojson() accepts one (e.g. from a government open-data portal).
"""
import math
import json
from typing import List, Optional, Sequence, Tuple

from .core import LAYERS, Part, label_in_box
from .objects import text_label, leader, place

Point = Tuple[float, float]


# ---------------------------------------------------------------- projection

def _Y(lat):
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


class MapProjection:
    """Mercator projection fitted (aspect preserved, centred) inside a pixel rectangle."""

    def __init__(self, lon0, lat0, lon1, lat1, rect):
        self.lon0, self.lon1, self.lat0, self.lat1 = lon0, lon1, lat0, lat1
        x0, y0, x1, y1 = rect
        dw, dh = lon1 - lon0, _Y(lat1) - _Y(lat0)
        self.s = min((x1 - x0) / dw, (y1 - y0) / dh)
        self.ox = x0 + ((x1 - x0) - dw * self.s) / 2
        self.oy = y1 - ((y1 - y0) - dh * self.s) / 2   # y grows downward
        self.bbox = (lon0, lat0, lon1, lat1)

    def xy(self, lon, lat) -> Point:
        return (self.ox + (lon - self.lon0) * self.s,
                self.oy - (_Y(lat) - _Y(self.lat0)) * self.s)

    def inside(self, lon, lat):
        return self.lon0 <= lon <= self.lon1 and self.lat0 <= lat <= self.lat1


def great_circle(lon1, lat1, lon2, lat2, n=80, lift=0.0) -> List[Point]:
    """Spherical interpolation between two points, returned as (lon, lat) list.
    lift>0 adds an altitude bulge (degrees of latitude) for a visible arc."""
    def vec(lo, la):
        lo, la = math.radians(lo), math.radians(la)
        return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))
    a, b = vec(lon1, lat1), vec(lon2, lat2)
    omega = math.acos(max(-1, min(1, sum(p * q for p, q in zip(a, b)))))
    out = []
    for i in range(n + 1):
        t = i / n
        if omega < 1e-9:
            v = a
        else:
            k1 = math.sin((1 - t) * omega) / math.sin(omega)
            k2 = math.sin(t * omega) / math.sin(omega)
            v = tuple(k1 * a[j] + k2 * b[j] for j in range(3))
        lo = math.degrees(math.atan2(v[1], v[0]))
        la = math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))
        if lift:
            la += lift * math.sin(math.pi * t)
        out.append((lo, la))
    return out


def nearest_point(lon, lat, polylines) -> Point:
    """Exact vertex of a river polyline nearest to a coordinate (so pointers land on the river)."""
    best, bd = None, float("inf")
    for line in polylines:
        for x, y in line:
            d = (x - lon) ** 2 + (y - lat) ** 2
            if d < bd:
                best, bd = (x, y), d
    if best is None:
        raise ValueError("no river vertices")
    return best


# ---------------------------------------------------------------- data loaders

def load_countries():
    """Return list of dicts: name, iso3, polygons (list of [(lon,lat),...]) from bundled data."""
    import warnings
    import geopandas as gpd
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)   # geopandas.datasets is deprecated but bundled
        path = gpd.datasets.get_path("naturalearth_lowres")
    world = gpd.read_file(path)
    out = []
    for _, row in world.iterrows():
        geom = row.geometry
        polys = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
        rings = [list(p.exterior.coords) for p in polys]
        out.append({"name": row["name"], "iso3": row.get("iso_a3", ""), "rings": rings,
                    "bounds": geom.bounds})
    return out


def find_country(countries, name):
    hit = [c for c in countries if c["name"].lower() == name.lower() or c["iso3"] == name.upper()]
    if not hit:
        raise ValueError(f"country not found: {name!r}. Examples: {[c['name'] for c in countries[:8]]}")
    return hit[0]


def load_rivers(lon0, lat0, lon1, lat1) -> List[List[Point]]:
    """River centrelines inside a lon/lat box, from basemap-data (free, offline)."""
    import matplotlib
    matplotlib.use("Agg")
    from mpl_toolkits.basemap import Basemap
    m = Basemap(projection="cyl", llcrnrlat=lat0, urcrnrlat=lat1, llcrnrlon=lon0,
                urcrnrlon=lon1, resolution="i")
    raw = m._readboundarydata("rivers")
    segments = raw[0] if isinstance(raw, tuple) else raw   # (segments, type codes)
    return [[(float(x), float(y)) for x, y in seg] for seg in segments]


def load_cities(country_code: str, min_population: int = 0):
    """Cities for an ISO-2 country code, from geonamescache (offline)."""
    import geonamescache
    gc = geonamescache.GeonamesCache()
    out = []
    for c in gc.get_cities().values():
        if c.get("countrycode") == country_code and c.get("population", 0) >= min_population:
            out.append({"name": c["name"], "lon": c["longitude"], "lat": c["latitude"],
                        "pop": c["population"]})
    return sorted(out, key=lambda c: -c["pop"])


def load_geojson(path):
    """Optional: province or state polygons from a free GeoJSON file you provide."""
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------- drawing layers

def _path_d(rings, proj):
    d = []
    for ring in rings:
        pts = [proj.xy(lo, la) for lo, la in ring]
        if not pts:
            continue
        d.append("M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts) + " Z")
    return " ".join(d)


def add_countries(scene, proj, countries, highlight: Optional[Sequence[str]] = None, layer="ground"):
    """Draw all countries in view. Named countries get the highlight colour; the rest stay muted."""
    c = scene.style["c"]
    cap = scene.style["max_line_px"](scene.h)
    hl = {h.lower() for h in (highlight or [])}
    lo0, la0, lo1, la1 = proj.bbox
    for k, co in enumerate(countries):
        b = co["bounds"]
        if b[2] < lo0 or b[0] > lo1 or b[3] < la0 or b[1] > la1:
            continue
        is_hl = co["name"].lower() in hl
        fill = c["accent"] if is_hl else c["land"]
        opacity = 0.42 if is_hl else 1.0
        stroke = c["accent"] if is_hl else c["land_edge"]
        sw = cap * 0.6 if is_hl else cap * 0.35
        d = _path_d(co["rings"], proj)
        svg = (f'<path d="{d}" fill="{fill}" fill-opacity="{opacity}" stroke="{stroke}" '
               f'stroke-width="{sw:.2f}" stroke-linejoin="round"/>')
        scene.add(f"country_{co['iso3'] or k}", layer, lambda sc, s, svg=svg: svg,
                  parts=[Part("country", (0, 0, scene.w, scene.h), "body")])


def add_rivers(scene, proj, segments, name_prefix="river", layer="back", highlight=True,
               min_points=0):
    """Draw river centrelines in view. The offline data has no names or class codes, so use
    min_points (vertex count) to keep only the long, major segments; tributaries are noise on
    an explainer map. highlight=False draws them muted."""
    c = scene.style["c"]
    cap = scene.style["max_line_px"](scene.h)
    w = cap * (0.55 if highlight else 0.4)
    col = c["accent"] if highlight else c["line"]
    lo0, la0, lo1, la1 = proj.bbox
    for i, seg in enumerate(segments):
        if len(seg) < min_points:
            continue
        if not any(lo0 <= x <= lo1 and la0 <= y <= la1 for x, y in seg):
            continue
        pts = [proj.xy(x, y) for x, y in seg]
        d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        svg = (f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w:.2f}" '
               f'stroke-linecap="round" stroke-linejoin="round"/>')
        scene.add(f"{name_prefix}{i}", layer, lambda sc, s, svg=svg: svg,
                  parts=[Part("river", (0, 0, scene.w, scene.h), "line", line_w=w)])


def add_city(scene, proj, name, lon, lat, label_dx=40, label_dy=-30, t0=0.0, size=None,
             draw_t=(0.4, 0.9), dot=True, layer="label"):
    """City dot, exact-position pointer and a free label. The pointer draws on from the label."""
    c = scene.style["c"]
    x, y = proj.xy(lon, lat)
    h = scene.h
    size = size or max(20, h * 0.024)
    lx, ly = x + label_dx, y + label_dy
    if dot:
        r = max(3.0, h * 0.0045)
        scene.add(f"dot_{name}", "label", lambda sc, s, x=x, y=y, r=r: (
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{c["ink"]}" stroke="{c["bg"]}" stroke-width="1"/>'),
            parts=[Part("dot", (x - r, y - r, x + r, y + r), "body")], t0=t0)
    # pointer from label edge to the exact city point
    anchor_x = lx - (4 if label_dx >= 0 else -4)
    anchor_y = ly - size * 0.35
    place(scene, f"pointer_{name}", "leader", leader, w=scene.w, h=h, x=0, y=0,
          t0=t0, animated=True, x0=anchor_x, y0=anchor_y, x1=x, y1=y)
    scene.items[-1].grow(t0 + draw_t[0], t0 + draw_t[1])
    place(scene, f"label_{name}", "label", text_label, w=scene.w, h=h, x=lx, y=ly, t0=t0,
          text=name, size=size, color=c["ink"], anchor="start" if label_dx >= 0 else "end")


def add_tag(scene, proj, text, lon, lat, label_xy, t0=0.0, t1=None, size=None, color=None,
            draw_t=(0.3, 0.8)):
    """Any named point (river, region, pin) with an exact pointer to (lon,lat) and a label
    placed at label_xy (scene px). Use it for rivers via nearest_point()."""
    c = scene.style["c"]
    x, y = proj.xy(lon, lat)
    lx, ly = label_xy
    size = size or max(20, scene.h * 0.024)
    place(scene, f"tag_pointer_{text}", "leader", leader, w=scene.w, h=scene.h, t0=t0, t1=t1,
          animated=True, x0=lx, y0=ly - size * 0.35, x1=x, y1=y)
    scene.items[-1].grow(t0 + draw_t[0], t0 + draw_t[1])
    place(scene, f"tag_{text}", "label", text_label, w=scene.w, h=scene.h, x=lx, y=ly, t0=t0,
          t1=t1, text=text, size=size, color=color or c["ink"], anchor="start")


def fly_path(scene, item, proj, lonlat_path, t0, t1, rot_offset=90.0, trail_color=None,
             ease="ease"):
    """Make an object fly along a lon/lat path (e.g. great_circle). Optional fading trail."""
    px = [proj.xy(lo, la) for lo, la in lonlat_path]
    item.follow(px, t0, t1, scene.fps, ease=ease, orient=True, rot_offset=rot_offset)
    if trail_color:
        cap = scene.style["max_line_px"](scene.h)
        w = cap * 0.9

        def draw(sc, s, px=px):
            k = max(2, int(len(px) * s.get("draw", 1.0)))
            d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in px[:k])
            return (f'<path d="{d}" fill="none" stroke="{trail_color}" stroke-width="{w:.2f}" '
                    f'stroke-linecap="round" opacity="0.8"/>')

        tr = scene.add(f"trail_{item.name}", "effect", draw,
                       parts=[Part("trail", (0, 0, scene.w, scene.h), "line", line_w=w)],
                       t0=t0, t1=t1 + 0.6)
        tr.grow(t0, t1, ease="linear")
    return item


def highlight_river_near(scene, proj, segments, lon, lat, radius_deg=0.6, min_points=0,
                         name="river_highlight", layer="back"):
    """Draw only the river segment(s) passing within radius_deg of (lon, lat) in the accent
    colour, so a named river stands out from the muted network. Returns the item count."""
    c = scene.style["c"]
    cap = scene.style["max_line_px"](scene.h)
    w = cap * 0.7
    n = 0
    for i, seg in enumerate(segments):
        if len(seg) < min_points:
            continue
        if not any((x - lon) ** 2 + (y - lat) ** 2 <= radius_deg ** 2 for x, y in seg):
            continue
        pts = [proj.xy(x, y) for x, y in seg]
        d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        svg = (f'<path d="{d}" fill="none" stroke="{c["accent"]}" stroke-width="{w:.2f}" '
               f'stroke-linecap="round" stroke-linejoin="round"/>')
        scene.add(f"{name}_{i}", layer, lambda sc, s, svg=svg: svg,
                  parts=[Part("river_hl", (0, 0, scene.w, scene.h), "line", line_w=w)])
        n += 1
    return n


def add_geojson_regions(scene, proj, geojson, highlight_names=(), name_key="name", layer="ground"):
    """Draw Polygon/MultiPolygon features from a GeoJSON dict (provinces, states, districts).

    Use a free, citable source (government open-data portal, Natural Earth, GADM for
    non-commercial use). Features whose name_key value is in highlight_names are accented.
    """
    c = scene.style["c"]
    cap = scene.style["max_line_px"](scene.h)
    hl = {h.lower() for h in highlight_names}
    for k, feat in enumerate(geojson.get("features", [])):
        geom = feat.get("geometry") or {}
        props = feat.get("properties") or {}
        name = str(props.get(name_key, f"region{k}"))
        if geom.get("type") == "Polygon":
            polys = [geom["coordinates"]]
        elif geom.get("type") == "MultiPolygon":
            polys = geom["coordinates"]
        else:
            continue
        rings = [ring for poly in polys for ring in poly[:1]]   # outer rings only
        is_hl = name.lower() in hl
        d = _path_d([[(lo, la) for lo, la in ring] for ring in rings], proj)
        fill = c["accent"] if is_hl else c["land"]
        svg = (f'<path d="{d}" fill="{fill}" fill-opacity="{0.42 if is_hl else 1.0}" '
               f'stroke="{c["accent"] if is_hl else c["land_edge"]}" '
               f'stroke-width="{cap * (0.6 if is_hl else 0.35):.2f}" stroke-linejoin="round"/>')
        scene.add(f"region_{k}_{name}", layer, lambda sc, s, svg=svg: svg,
                  parts=[Part("region", (0, 0, scene.w, scene.h), "body")])
