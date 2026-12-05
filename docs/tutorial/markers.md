# Markers

The default marker is a down-arrow pin, but you can swap it for emojis, [Font Awesome icons](https://fontawesome.com/), or fixed-size circles. Marker styling uses plain CSS dicts, no special imports needed.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map, CircleStyle, StrokeStyle, FillStyle

m = Map(title="Marker Styles")

# Emoji marker
m.add_point(
    point=Point(5.1214, 52.0906),
    marker="🏛️",
    tooltip="**Dom Tower** (emoji marker)",
)

# Font Awesome icon marker with custom CSS
m.add_point(
    point=Point(5.1260, 52.0838),
    marker="fa-house",
    tooltip="**Centraal Museum** (Font Awesome marker)",
    marker_style={"font-size": "24px", "color": "green"},
)

# Circle marker (fixed pixel size, doesn't scale with zoom)
m.add_circle(
    point=Point(5.1475, 52.0853),
    tooltip="**Rietveld Schröder House** (circle marker)",
    style=CircleStyle(
        radius=12,
        stroke=StrokeStyle(color="#8e44ad", weight=2),
        fill=FillStyle(color="#8e44ad", opacity=0.5),
    ),
)

m.to_html("markers.html")

print(m.to_html()) # markdown-exec: hide
```

## How it works

**`marker`** controls what's displayed at the point:

- Bare names like `"home"` → Glyphicon prefix added
- Names starting with `"fa-"` → `"fa-solid"` prefix added automatically
- Full CSS class strings like `"fa-solid fa-house"` → used as-is
- Non-ASCII text (emojis, any unicode) → rendered as a text `DivIcon`

**`marker_style`** is a plain CSS dict. Any CSS property works: `font-size`, `color`, `text-shadow`, etc.

**`add_circle()`** draws a `CircleMarker`, a circle that stays the same pixel size at every zoom level. Useful when you don't want markers overlapping at low zoom.

!!! tip "Captions below markers"

    The `caption` parameter places a text label just below any marker:

    ```python
    m.add_point(pt, marker="fa-location-dot", caption="CPT-01")
    m.add_point(pt, marker="📍", caption="Site office", caption_style={"font-size": "14px"})
    ```

    For marker and caption styling, pass a CSS dict, any CSS property is valid.

## Many points at once

`add_points()` draws a whole set of markers as a single GeoJSON layer instead of one Leaflet marker per point. Reach for it when a loop over `add_point()` would turn hundreds of points into an HTML file that takes seconds to open.

```python exec="true" html="true" source="tabbed-right"
import requests
from shapely.geometry import shape
from mapyta import Map

# The cone penetration tests in the centre of Utrecht, from the BRO (Basisregistratie Ondergrond)
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-cpts.geojson"
cpts = requests.get(URL, timeout=30).json()["features"]

# The quality class the BRO registers for each test
QUALITY = {
    "klasse1": ("#1a9850", "Class 1"),
    "klasse2": ("#91cf60", "Class 2"),
    "klasse3": ("#fee08b", "Class 3"),
    "klasse4": ("#d73027", "Class 4"),
    "onbekend": ("#999999", "Unknown"),
    "nvt": ("#cccccc", "Not applicable"),
}

points, captions, colors, tooltips = [], [], [], []
for cpt in cpts:
    properties = cpt["properties"]
    color, label = QUALITY[properties["quality_class"]]
    points.append(shape(cpt["geometry"]))
    captions.append(properties["bro_id"])
    colors.append(color)
    tooltips.append(f"**{properties['bro_id']}**\n\nDate: {properties['date']}\n\nDepth: {properties['final_depth']} m\n\nQuality: {label}")

m = Map(title="Cone penetration tests")
m.add_points(
    points=points,
    marker="triangle-bottom",
    captions=captions,
    colors=colors,
    tooltips=tooltips,
    name="CPTs",
    min_zoom_caption=17,
)
m.add_legend(entries=list(QUALITY.values()), title="Quality class")

m.to_html("bulk-points.html")

print(m.to_html()) # markdown-exec: hide
```

Zoom past level 17 and the captions appear; the markers themselves stay visible at every zoom.
