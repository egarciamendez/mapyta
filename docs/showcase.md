---
hide:
  - navigation
---

# Showcase

**One import. A few method calls. A full interactive map.**

This page is the whole of mapyta on a single scroll. Every map below is
**real** — rendered live in your browser from the exact code shown. Skim it
top to bottom to see what mapyta can do, then follow the
*→ Full tutorial* link under any section for the details.

New to mapyta? Install it and you're ready:

```bash
uv add mapyta
# or
pip install mapyta
```

<div class="grid cards" markdown>

- 🗺️ **[Your first map](#your-first-map)**
- 📐 **[Geometries](#shapely-native-geometry)**
- 📌 **[Markers](#markers-your-way)**
- 💬 **[Tooltips & popups](#markdown-tooltips-and-popups)**
- 🎨 **[Choropleth](#choropleth)**
- 🔥 **[Heatmap](#heatmap)**
- 🔵 **[Clusters](#marker-clusters)**
- 🗂️ **[DataFrame](#dataframe-in-one-line)**
- 🔍 **[Search](#search-box)**
- ✏️ **[Drawing](#let-users-draw)**
- 🎞️ **[Animation](#animation)**
- 📤 **[Export](#export-anywhere)**

</div>

---

## Your first map

The smallest complete map: one point, a hover tooltip, and a click popup.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map

m = Map(title="Hello Utrecht")
m.add_point(
    point=Point(5.1214, 52.0906),  # the Dom Tower
    tooltip="**Utrecht**",
    popup="**Utrecht**\nCity in the Netherlands\nPopulation: ~374k",
    caption="UTR",
)

print(m.to_html())  # markdown-exec: hide
```

[→ Full tutorial: Your First Map](tutorial/first-map.md)

---

## Shapely-native geometry

Pass `Point`, `LineString`, and `Polygon` straight from Shapely — no
conversion, no wrappers. Style each with plain dicts.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point, LineString, Polygon
from mapyta import Map

m = Map(title="Geometries")
m.add_polygon(
    polygon=Polygon([
        (5.1268, 52.0974), (5.1298, 52.0853), (5.1224, 52.0787), (5.1155, 52.0809), (5.1120, 52.0847),
        (5.1097, 52.0839), (5.1088, 52.0850), (5.1050, 52.0818), (5.0983, 52.0852), (5.1063, 52.0910),
        (5.1063, 52.0936), (5.1107, 52.0957), (5.1152, 52.0971), (5.1196, 52.0964),
    ]),
    tooltip="**Binnenstad**",
    stroke={"color": "green", "weight": 2},
    fill={"color": "blue", "opacity": 0.15},
)
m.add_linestring(
    line=LineString([
        (5.1112, 52.0902), (5.1105, 52.0906), (5.1094, 52.0919), (5.1122, 52.0927), (5.1145, 52.0930),
        (5.1148, 52.0931), (5.1149, 52.0924), (5.1153, 52.0918), (5.1164, 52.0909), (5.1171, 52.0907),
        (5.1199, 52.0909), (5.1201, 52.0903), (5.1211, 52.0906),
    ]),
    tooltip="**Walking route**\n*Centraal → Dom Tower*",
    stroke={"color": "red", "weight": 4, "dash_array": "10 6"},
)
m.add_point(Point(5.1214, 52.0906), marker="📍", tooltip="**Dom Tower**")
m.set_bounds(padding=0.005)

print(m.to_html())  # markdown-exec: hide
```

[→ Full tutorial: Lines & Polygons](tutorial/geometries.md)

---

## Markers your way

Emoji, [Font Awesome](https://fontawesome.com/) icons, or fixed-size circle
markers — mix them freely, styled with CSS dicts.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map, CircleStyle, StrokeStyle, FillStyle

m = Map(title="Marker Styles")
m.add_point(Point(5.1214, 52.0906), marker="🏛️", tooltip="**Dom Tower** (emoji)")
m.add_point(
    point=Point(5.1260, 52.0838),
    marker="fa-house",
    tooltip="**Centraal Museum** (Font Awesome)",
    marker_style={"font-size": "24px", "color": "green"},
)
m.add_circle(
    point=Point(5.1475, 52.0853),
    tooltip="**Rietveld House** (circle)",
    style=CircleStyle(radius=12, stroke=StrokeStyle(color="#8e44ad", weight=2), fill=FillStyle(color="#8e44ad", opacity=0.5)),
)
m.set_bounds(padding=0.005)

print(m.to_html())  # markdown-exec: hide
```

[→ Full tutorial: Markers](tutorial/markers.md)

---

## Markdown tooltips and popups

Tooltips and popups take **Markdown** — bold, italic, links, lists, and code —
so hover and click text stays readable without hand-written HTML.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map

m = Map(title="Rich Text")
m.add_point(
    point=Point(5.1214, 52.0906),
    marker="📖",
    tooltip="**Dom Tower**\n*tallest church tower in NL*",
    popup="### Dom Tower\n\n- Built: **1382**\n- Height: `112.5 m`\n- [Wikipedia](https://en.wikipedia.org/wiki/Dom_Tower,_Utrecht)",
    popup_style={"width": 280, "height": 150},
)

print(m.to_html())  # markdown-exec: hide
```

[→ Full tutorial: Tooltips & Popups](tutorial/tooltips-popups.md)

---

## Choropleth

Shade regions by a numeric value and get a color legend automatically.

```python exec="true" html="true" source="tabbed-right"
import requests
from mapyta import Map

# The ten districts (wijken) of Utrecht with their population on 1 January 2024, from CBS
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-districts.geojson"
geojson = requests.get(URL, timeout=30).json()

m = Map(title="Population Density in Utrecht")
m.add_choropleth(
    geojson_data=geojson,
    value_column="density",
    key_on="feature.properties.name",
    legend_name="Residents per km²",
    hover_fields=["name", "population", "density"],
    fill_opacity=0.7,
)

print(m.to_html())  # markdown-exec: hide
```

[→ Full tutorial: Choropleth Maps](tutorial/choropleth.md)

---

## Heatmap

For dense point data, a heatmap shows intensity patterns at a glance.

```python exec="true" html="true" source="tabbed-right"
import requests
from shapely.geometry import shape
from mapyta import Map, HeatmapStyle

# The national monuments (rijksmonumenten) in the centre of Utrecht, from the Rijksdienst voor het Cultureel Erfgoed
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-monuments.geojson"
monuments = requests.get(URL, timeout=30).json()["features"]

m = Map(title="Monument Density")
m.add_heatmap(points=[shape(monument["geometry"]) for monument in monuments], style=HeatmapStyle(radius=20, blur=15, min_opacity=0.4))

print(m.to_html())  # markdown-exec: hide
```

[→ Full tutorial: Heatmaps](tutorial/heatmaps.md)

---

## Marker clusters

Hundreds of markers stay readable — nearby points group into numbered bubbles
that expand as you zoom in.

```python exec="true" html="true" source="tabbed-right"
import requests
from shapely.geometry import shape
from mapyta import Map

# The national monuments (rijksmonumenten) in the centre of Utrecht, from the Rijksdienst voor het Cultureel Erfgoed
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-monuments.geojson"
monuments = requests.get(URL, timeout=30).json()["features"]

# Leave out the houses: churches, bridges, almshouses and the like remain
landmarks = [monument for monument in monuments if monument["properties"]["category"] != "Woningen en woningbouwcomplexen"]

m = Map(title="Utrecht Monuments")
m.add_marker_cluster(
    points=[shape(monument["geometry"]) for monument in landmarks],
    labels=["🏛️"] * len(landmarks),
    tooltips=[f"**{monument['properties']['type']}**\nRijksmonument {monument['properties']['number']}" for monument in landmarks],
    name="Monuments",
)

print(m.to_html())  # markdown-exec: hide
```

[→ Full tutorial: Marker Clusters](tutorial/clusters.md)

---

## DataFrame in one line

Already have your data in Pandas or Polars? Point `add_dataframe()` at a WKT
geometry column and every other column becomes a hover field.

```python exec="true" html="true" source="tabbed-right"
import pandas as pd
from mapyta import Map

df = pd.DataFrame({
    "geometry": ["POINT (4.9008 52.3791)", "POINT (5.1089 52.0908)", "POINT (4.4665 51.9243)"],
    "city": ["Amsterdam", "Utrecht", "Rotterdam"],
    "population": [931_298, 374_238, 670_610],
})

m = Map(title="Dutch Cities")
m.add_dataframe(df, hover_fields=["city", "population"])

print(m.to_html())  # markdown-exec: hide
```

[→ Full tutorial: DataFrames](tutorial/dataframe.md) ·
[GeoPandas](tutorial/geodataframe.md)

---

## Search box

`add_search_control()` drops in a search box that centers the map on the
matching feature — labels are inferred automatically.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map

m = Map(title="City Finder")
m.add_point(Point(4.9008, 52.3791), marker="🏙️", caption="Amsterdam")
m.add_point(Point(5.1089, 52.0908), marker="🏙️", caption="Utrecht")
m.add_point(Point(4.4665, 51.9243), marker="🏙️", caption="Rotterdam")
m.add_point(Point(4.3245, 52.0809), marker="🏙️", caption="Den Haag")
m.add_point(Point(5.4798, 51.4430), marker="🏙️", caption="Eindhoven")
m.add_search_control(placeholder="Find city...")

print(m.to_html())  # markdown-exec: hide
```

[→ Full tutorial: Search Control](tutorial/search.md)

---

## Let users draw

Turn on drawing tools and let users sketch markers, lines, and polygons —
then capture what they drew.

```python exec="true" html="true" source="tabbed-right"
from mapyta import Map, MapConfig

m = Map(title="Drawing demo", center=(52.0907, 5.1214), config=MapConfig(zoom_start=13))
m.enable_draw()

print(m.to_html())  # markdown-exec: hide
```

Use the toolbar in the map's top-left corner to draw a shape.

[→ Full tutorial: Drawing Tools](tutorial/drawing.md)

---

## Animation

Ant paths trace a route with marching-ants motion, making direction of travel
obvious at a glance.

```python exec="true" html="true" source="tabbed-right"
import requests
from shapely.geometry import shape
from mapyta import Map

# The railway from Amsterdam Centraal to Eindhoven Centraal via Utrecht and 's-Hertogenbosch, from ProRail
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/intercity-amsterdam-eindhoven.geojson"
route = shape(requests.get(URL, timeout=30).json()["features"][0]["geometry"])

m = Map(title="Intercity route — Amsterdam to Eindhoven")
m.add_ant_path(route, tooltip="**Amsterdam → Eindhoven**", color="#e74c3c", pulse_color="#ffffff", weight=5, delay=400)
m.set_bounds(padding=0.08)

print(m.to_html())  # markdown-exec: hide
```

[→ Full tutorial: Animated Layers](tutorial/animated.md)

---

## Export anywhere

The same map exports to HTML, PNG (file, raw bytes, or an in-memory buffer),
and GeoJSON — sync or async.

```python
# HTML — always works, no extra dependencies
m.to_html("map.html")               # write a standalone file
html_string = m.to_html()           # or get it as a string

# PNG — needs mapyta[export] and a Chromium-based browser
m.to_image("map.png", scale=2.0)    # high-DPI file
png_bytes = m.to_image()            # raw PNG bytes in memory
buf = m.to_bytesio()                # io.BytesIO, for Flask/FastAPI/Django responses
png_bytes = await m.to_image_async()  # async variant

# GeoJSON — every feature you added, back out as a FeatureCollection
fc = m.to_geojson()                 # a dict
m.to_geojson("map.geojson")         # or a file
```

[→ Full tutorial: Export](tutorial/export.md)

---

## Where to next

<div class="grid cards" markdown>

- 📚 **[Tutorial](tutorial/index.md)** — learn mapyta from zero, one concept per page.
- 🔧 **[API reference](API%20reference/index.md)** — every class, method, and parameter.
- 🐙 **[GitHub](https://github.com/egarciamendez/mapyta)** — source, issues, and releases.

</div>
