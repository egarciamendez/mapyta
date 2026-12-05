# Text Annotations

Sometimes you need a floating label on the map, not tied to a marker, just text at a location.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map

m = Map(title="Annotations")

m.add_text(
    point=Point(5.1214, 52.0906),
    text="Utrecht Centrum",
    style={
        "font-size": "16px",
        "color": "black",
        "background-color": "white",
        "padding": "2px 4px",
        "border-radius": "4px",
        "border": "1px solid #ccc",
    },
)

print(m.to_html()) # markdown-exec: hide
```

**`add_text()`** accepts a Shapely `Point(lon, lat)` or a plain `(lat, lon)` tuple. The `style` parameter is a CSS dict, any CSS property works.

## Site plans with icon markers

For geotechnical or infrastructure projects you often need a site plan with survey markers, borehole locations, or measurement points.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map, MapConfig

# Cone penetration tests at the Grifthoek in Utrecht, as registered in the BRO
surveys = [
    {"lon": 5.12589, "lat": 52.09945, "name": "CPT000000017426", "x_rd": 137095, "y_rd": 456833},
    {"lon": 5.12685, "lat": 52.09840, "name": "CPT000000017435", "x_rd": 137160, "y_rd": 456715},
    {"lon": 5.12661, "lat": 52.09887, "name": "CPT000000017436", "x_rd": 137144, "y_rd": 456768},
    {"lon": 5.12598, "lat": 52.09906, "name": "CPT000000017437", "x_rd": 137101, "y_rd": 456789},
    {"lon": 5.12678, "lat": 52.09929, "name": "CPT000000017459", "x_rd": 137156, "y_rd": 456815},
    {"lon": 5.12613, "lat": 52.09875, "name": "CPT000000025617", "x_rd": 137111, "y_rd": 456755},
    {"lon": 5.12546, "lat": 52.09882, "name": "CPT000000036217", "x_rd": 137065, "y_rd": 456763},
]

m = Map(
    title="CPT Survey Locations",
    config=MapConfig(tile_layer="openstreetmap", zoom_start=18),
)

for s in surveys:
    m.add_point(
        point=Point(s["lon"], s["lat"]),
        marker="fa-location-dot",
        tooltip=f'**Naam:** {s["name"]}\n\nx [m RD] = {s["x_rd"]}\n\ny [m RD] = {s["y_rd"]}',
        marker_style={"color": "black"},
        caption=s["name"],
    )

m.to_html("site_plan.html")

print(m.to_html()) # markdown-exec: hide
```

**`marker`** supports bare FontAwesome names (`"fa-location-dot"`), the `"fa-solid"` prefix is added automatically. You can also use emoji (`"📍"`) or full CSS class strings.

**`caption`** works with any marker type. By default it has a transparent background; pass a `caption_style` CSS dict to override. Plain strings are HTML-escaped and shown literally; wrap the text in `RawHTML` to render inline markup such as `<sub>` or `<sup>`:

```python
from shapely.geometry import Point
from mapyta import RawHTML

pt = Point(5.12589, 52.09945)
m.add_point(pt, marker="fa-location-dot", caption=RawHTML("R<sub>c;cal</sub>"))
```

!!! tip "Mix marker types on the same map"

    ```python
    m.add_point(pt, marker="fa-location-dot", marker_style={"color": "red"}, caption="CPT-01")
    m.add_point(pt, marker="🏗️", caption="Site office")
    ```
