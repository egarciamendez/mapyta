# Lines & Polygons

Points are useful, but maps really come alive with shapes. Let's draw a walking route and highlight a neighbourhood in Utrecht.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import LineString, Polygon
from mapyta import Map, StrokeStyle, FillStyle

m = Map(title="Utrecht Walk")

route = LineString([
    (5.1112, 52.0902),  # Utrecht Centraal, Stationsplein
    (5.1105, 52.0906),
    (5.1094, 52.0919),  # Smakkelaarshoek
    (5.1122, 52.0927),  # Vredenburg
    (5.1145, 52.0930),
    (5.1148, 52.0931),  # corner of Lange Viestraat
    (5.1149, 52.0924),
    (5.1153, 52.0918),  # Lange Elisabethstraat
    (5.1164, 52.0909),  # Steenweg
    (5.1171, 52.0907),
    (5.1199, 52.0909),  # Choorstraat
    (5.1201, 52.0903),  # Maartensbrug
    (5.1211, 52.0906),  # Domplein, at the Dom Tower
])
m.add_linestring(
    line=route,
    tooltip="**Walking route**\n*Centraal → Dom Tower*",
    stroke=StrokeStyle(color="#e74c3c", weight=4, dash_array="10 6"),
)

wittevrouwen = Polygon([
    (5.1333, 52.1005), (5.1361, 52.0997), (5.1379, 52.0985), (5.1381, 52.0976),
    (5.1381, 52.0956),  # south-east corner, on the Biltstraat
    (5.1262, 52.0950),  # south-west corner, at the Wittevrouwenbrug
    (5.1261, 52.0961), (5.1269, 52.0975), (5.1267, 52.0978), (5.1291, 52.0983),
    (5.1290, 52.1001), (5.1313, 52.1005),
])
m.add_polygon(
    polygon=wittevrouwen,
    tooltip="**Wittevrouwen**\nHistoric neighbourhood",
    stroke=StrokeStyle(color="#2ecc71", weight=2),
    fill=FillStyle(color="#2ecc71", opacity=0.15),
)

m.to_html("utrecht_walk.html")

print(m.to_html()) # markdown-exec: hide # markdown-exec: hide
```

## How it works

**Coordinates are always `(longitude, latitude)`**, that's the Shapely convention (x, y). Map handles the flip to Leaflet's `(lat, lon)` internally.

**`StrokeStyle`** controls borders and lines. Fields: `color`, `weight` (pixels), `opacity`, and `dash_array` (SVG pattern like `"10 6"` for dashes).

**`FillStyle`** controls polygon fills: `color` and `opacity`. Skip it for the default blue at 20% opacity.

**Markdown in tooltips** supports `**bold**`, `*italic*`, `` `code` ``, `[links](url)`, `# headers`, and `- list items`. Use `\n` for line breaks.

!!! info "All geometry types"

    Map handles every Shapely geometry: `Point`, `LineString`, `Polygon`, `MultiPoint`, `MultiLineString`, `MultiPolygon`, and `LinearRing`. Use specific methods or **`add_geometry()`** which auto-dispatches by type:

    ```python
    m.add_geometry(some_shapely_object, tooltip="Works for any type")
    ```

!!! info "Style with dicts or dataclass objects"

    `StrokeStyle`, `FillStyle`, and `CircleStyle` accept either a dataclass instance or a plain dict with the same keys:

    ```python exec="true" html="true" source="tabbed-left"
    from shapely.geometry import Polygon
    from mapyta import Map

    m = Map(title="Quick styling")
    # Griftpark
    poly = Polygon([
        (5.1260, 52.0993), (5.1277, 52.0982), (5.1289, 52.0984), (5.1283, 52.0999),
        (5.1295, 52.1021), (5.1262, 52.1022), (5.1248, 52.1012), (5.1240, 52.1018),
        (5.1238, 52.1006), (5.1253, 52.0997), (5.1246, 52.0990),
    ])

    m.add_polygon(
        poly,
        stroke={"color": "red", "weight": 4},
        fill={"color": "red", "opacity": 0.15},
    )

    print(m.to_html()) # markdown-exec: hide # markdown-exec: hide
    ```

    Use dataclass objects when you want IDE autocomplete or want to reuse a style across multiple geometries:

    ```python exec="true" html="true" source="tabbed-left"
    from shapely.geometry import Polygon
    from mapyta import Map, StrokeStyle

    m = Map(title="Reusable styles")
    my_stroke = StrokeStyle(color="red", weight=4)

    griftpark = Polygon([
        (5.1260, 52.0993), (5.1277, 52.0982), (5.1289, 52.0984), (5.1283, 52.0999),
        (5.1295, 52.1021), (5.1262, 52.1022), (5.1248, 52.1012), (5.1240, 52.1018),
        (5.1238, 52.1006), (5.1253, 52.0997), (5.1246, 52.0990),
    ])
    wilhelminapark = Polygon([
        (5.1415, 52.0861), (5.1423, 52.0870), (5.1424, 52.0880), (5.1419, 52.0896), (5.1411, 52.0908),
        (5.1403, 52.0900), (5.1399, 52.0890), (5.1387, 52.0882), (5.1387, 52.0880), (5.1390, 52.0871),
        (5.1389, 52.0862), (5.1391, 52.0859), (5.1399, 52.0856),
    ])
    m.add_polygon(griftpark, stroke=my_stroke)
    m.add_polygon(wilhelminapark, stroke=my_stroke)

    print(m.to_html()) # markdown-exec: hide # markdown-exec: hide
    ```

!!! tip "Polygons with holes"

    Pass interior rings as the second argument to `Polygon`, they render as cutouts:

    ```python exec="true" html="true" source="tabbed-left"
    from shapely.geometry import Polygon
    from mapyta import Map

    m = Map(title="Wilhelminapark")
    wilhelminapark = Polygon(
        [
            (5.1415, 52.0861), (5.1423, 52.0870), (5.1424, 52.0880), (5.1419, 52.0896), (5.1411, 52.0908),
            (5.1403, 52.0900), (5.1399, 52.0890), (5.1387, 52.0882), (5.1387, 52.0880), (5.1390, 52.0871),
            (5.1389, 52.0862), (5.1391, 52.0859), (5.1399, 52.0856),
        ],
        [[
            (5.1413, 52.0890), (5.1405, 52.0887), (5.1403, 52.0884), (5.1406, 52.0881),
            (5.1394, 52.0877), (5.1405, 52.0873), (5.1411, 52.0874),
        ]],
    )
    m.add_polygon(wilhelminapark, tooltip="**Wilhelminapark**, the hole is the pond!")

    print(m.to_html()) # markdown-exec: hide
    ```
