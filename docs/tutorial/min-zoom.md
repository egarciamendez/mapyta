# Zoom-dependent visibility

Sometimes a layer only makes sense when the user is zoomed in far enough. Street-level labels clutter a country-wide view; building outlines are invisible at national scale. The `min_zoom` parameter lets you attach a zoom threshold to any geometry: the layer is hidden below that zoom level and appears when the user crosses it.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point, LineString, Polygon
from mapyta import Map, StrokeStyle, FillStyle, MapConfig

m = Map(
    center=(52.090, 5.120),
    title="Zoom in to see more detail",
    config=MapConfig(zoom_start=12),
)

# Always visible — district outline
m.add_polygon(
    Polygon([
        (5.1268, 52.0974), (5.1298, 52.0853), (5.1224, 52.0787), (5.1155, 52.0809), (5.1120, 52.0847),
        (5.1097, 52.0839), (5.1088, 52.0850), (5.1050, 52.0818), (5.0983, 52.0852), (5.1063, 52.0910),
        (5.1063, 52.0936), (5.1107, 52.0957), (5.1152, 52.0971), (5.1196, 52.0964),
    ]),
    tooltip="**Binnenstad Utrecht**",
    stroke=StrokeStyle(color="#2c3e50", weight=2),
    fill=FillStyle(color="#ecf0f1", opacity=0.4),
)

# Visible from zoom 14 — the southern stretch of the main canal
m.add_linestring(
    LineString([
        (5.1232, 52.0817), (5.1229, 52.0819), (5.1225, 52.0823), (5.1225, 52.0829),
        (5.1227, 52.0837), (5.1227, 52.0843), (5.1219, 52.0863), (5.1213, 52.0884),
    ]),
    tooltip="Oudegracht",
    stroke=StrokeStyle(color="#e67e22", weight=3),
    min_zoom=14,
)

# Visible from zoom 15 — individual points of interest
m.add_point(Point(5.1214, 52.0906), marker="🏛️", tooltip="**Dom Tower**", min_zoom=15)
m.add_point(Point(5.1260, 52.0838), marker="🖼️", tooltip="**Centraal Museum**", min_zoom=15)
m.add_point(Point(5.1236, 52.0949), marker="📚", tooltip="**University Library**", min_zoom=15)

m.to_html("min_zoom.html")

print(m.to_html())  # markdown-exec: hide
```

Zoom in on the map to see the street appear at zoom 14, then the individual markers at zoom 15.

## How it works

Mapyta injects a small JavaScript block into the exported HTML. On every `zoomend` event, Leaflet checks each registered layer against its threshold and calls `addTo(map)` or `removeLayer()` accordingly:

```
zoom < min_zoom  →  layer hidden
zoom ≥ min_zoom  →  layer visible
```

The check also runs once on load, so layers start hidden if the initial zoom is below their threshold.

## Supported geometry types

`min_zoom` is available on every `add_*` method that places a layer:

| Method | Notes |
|--------|-------|
| `add_point()` | Hides the marker icon |
| `add_circle()` | Hides the circle marker |
| `add_linestring()` | Hides the polyline |
| `add_polygon()` | Hides the polygon |
| `add_multilinestring()` | Applies the threshold to each sub-line |
| `add_multipolygon()` | Applies the threshold to each sub-polygon |
| `add_multipoint()` | Applies the threshold to each sub-point |
| `add_marker_cluster()` | Hides the entire cluster group |
| `add_text()` | Hides the text annotation |
| `add_geometry()` | Dispatches to the correct method above |

## Parameters

| Value | Behaviour |
|-------|-----------|
| `None` (default) | Always visible |
| `0` | Always visible (treated the same as `None`) |
| `13` | Hidden below zoom 13, visible at 13 and above |

## Hiding only the caption

On `add_point`, you can hide the caption text while keeping the marker icon visible. Pass `min_zoom_caption` to set a separate zoom threshold for the caption:

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map, MapConfig

m = Map(center=(52.090, 5.120), config=MapConfig(zoom_start=12))

# Icon is always visible; the "Dom Tower" label appears only from zoom 15
m.add_point(
    Point(5.1214, 52.0906),
    marker="🏛️",
    caption="Dom Tower",
    min_zoom_caption=15,
)

print(m.to_html())  # markdown-exec: hide
```

`min_zoom_caption` is independent of `min_zoom`: if you set both, the icon uses `min_zoom` and the caption uses `min_zoom_caption`. `min_zoom_caption` is ignored when `caption` is not set.

## Combining with feature groups

`min_zoom` and feature groups are independent. A layer can belong to a group *and* have a zoom threshold. The group toggle controls whether the layer is in the map at all; `min_zoom` controls whether it is rendered at the current zoom within that group.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map

m = Map()

m.create_feature_group("🏛️ Museums")
m.add_point(Point(5.1214, 52.0906), marker="🏛️", tooltip="Dom Tower", min_zoom=14)
m.add_point(Point(5.1260, 52.0838), marker="🖼️", tooltip="Centraal Museum", min_zoom=14)

m.reset_target()
m.add_layer_control()

print(m.to_html())  # markdown-exec: hide
```

## Using add_geometry()

`add_geometry()` dispatches to the right method automatically, so you can use it with any Shapely type and still set `min_zoom`:

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point, LineString, Polygon
from mapyta import Map

m = Map()

# The Dom Tower and Zadelstraat, the street leading up to it
for geom in [Point(5.1214, 52.0906), LineString([(5.1185, 52.0899), (5.1203, 52.0904)])]:
    m.add_geometry(geom, tooltip="Zoom in to see me", min_zoom=14)

print(m.to_html())  # markdown-exec: hide
```
