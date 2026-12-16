# Maps

## Data sources (free, offline in this skill)

| Data | Source | Notes |
|---|---|---|
| Country outlines | geopandas bundled Natural Earth 110m (`naturalearth_lowres`) | needs geopandas 0.14.x; coarse but accurate at country scale |
| Rivers, coastlines, international borders | basemap-data (`rivers_*.dat`, `countries_*.dat`) | rivers have no names or class codes, and are fragmented |
| Cities | geonamescache (GeoNames) | 34,000+ cities with population; filter by country and population |
| Provinces, states, districts | user-supplied GeoJSON | use a free government open-data source; load with `load_geojson()` |

Check the license of any data the user supplies, and cite the source on the final credits.

## Projection

`MapProjection(lon0, lat0, lon1, lat1, rect)` uses Mercator and fits the box inside `rect=(x0,y0,x1,y1)` pixels with the aspect kept. Use one projection for every layer in a scene. Leave margins for labels and the subtitle band.

## Highlighting

- `add_countries(scene, proj, countries, highlight=["the example country"])`: highlighted countries get the accent colour at 42 percent opacity and a thin outline; the rest are muted.
- For a region within a country, use `add_geojson_regions(scene, proj, geojson, highlight_names=["Punjab"])`.
- Do not highlight everything. One or two highlighted regions per frame.

## Rivers

- `load_rivers(lon0, lat0, lon1, lat1)` returns centreline segments.
- `add_rivers(scene, proj, rivers, highlight=False, min_points=40)` draws a muted network of long segments.
- `highlight_river_near(scene, proj, rivers, lon, lat, radius_deg=0.3)` draws the accent river segments near a point.
- `nearest_point(lon, lat, rivers)` returns the exact river vertex nearest a coordinate. Use it for any pointer to a river, so the line lands on the water.
- The offline data is coarse. For an accurate named river, the user should supply a GeoJSON LineString file and draw it with the same path approach.

## Cities and pointers

```python
c = {x["name"]: x for x in load_cities("PK", min_population=500000)}
add_city(scene, proj, "Multan", c["Multan"]["lon"], c["Multan"]["lat"], label_dx=-200, label_dy=40, t0=1.2)
```

`add_city()` places a dot, a thin pointer from the label to the exact city point, and the label. The pointer draws on from the label after `t0 + 0.4` s.

`add_tag(scene, proj, "Indus River", lon, lat, label_xy=(x, y), t0=...)` does the same for any named point, such as a river vertex from `nearest_point()`.

## Flight and movement

```python
path = great_circle(islamabad_lon, islamabad_lat, karachi_lon, karachi_lat, n=60, lift=0.6)
m = place(scene, "missile", "object", missile, w=34, h=130, t0=2.2, t1=9.0)
fly_path(scene, m, proj, path, t0=2.2, t1=9.0, rot_offset=90, trail_color=alert)
```

- `great_circle()` interpolates on the sphere. `lift` adds a visible arc for long routes.
- `fly_path()` converts the path to pixels, moves the item at constant speed, rotates it to face the direction of travel, and can draw a trail.
- For a jet, use `jet` with `rot_offset=0`.

## Checks

- Every pointer target must come from projected coordinates, not by eye.
- Labels must not cover the highlighted country's name or a city dot. Move the label offset until they clear.
- Keep the map inside the frame and clear of the subtitle band.
