# Advanced

## Merge maps

Combine two `Map` instances with `+`. The left map's title and config are preserved; the right map's geometries and layers are added on top.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point, Polygon
from mapyta import Map

museums = Map(title="Combined")
museums.add_point(point=Point(5.1214, 52.0906), marker="🏛️", tooltip="**Dom Tower**")

parks = Map()
parks.add_polygon(
    polygon=Polygon([
        (5.1415, 52.0861), (5.1423, 52.0870), (5.1424, 52.0880), (5.1419, 52.0896), (5.1411, 52.0908),
        (5.1403, 52.0900), (5.1399, 52.0890), (5.1387, 52.0882), (5.1387, 52.0880), (5.1390, 52.0871),
        (5.1389, 52.0862), (5.1391, 52.0859), (5.1399, 52.0856),
    ]),
    tooltip="**Wilhelminapark**",
)

combined = museums + parks
combined.to_html("merged.html")

print(combined.to_html())
```

You can chain as many maps together as you like, `a + b + c`, and all geometries and layers combine.

## GeoJSON layers

Add raw GeoJSON as a styled layer with hover tooltips, useful when you already have `.geojson` files and don't need choropleth coloring.

```python exec="true" html="true" source="tabbed-right"
from mapyta import Map

geojson = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "properties": {"name": "Griftpark", "type": "park"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[
                    [5.1260, 52.0993], [5.1277, 52.0982], [5.1289, 52.0984], [5.1283, 52.0999],
                    [5.1295, 52.1021], [5.1262, 52.1022], [5.1248, 52.1012], [5.1240, 52.1018],
                    [5.1238, 52.1006], [5.1253, 52.0997], [5.1246, 52.0990], [5.1260, 52.0993],
                ]],
            },
        },
    ],
}

m = Map(title="GeoJSON Layer")
m.add_geojson(
    geojson,
    hover_fields=["name", "type"],
    style={"color": "#27ae60", "weight": 2, "fillOpacity": 0.1},
    highlight={"weight": 5, "fillOpacity": 0.3},
)

m.to_html("geojson_layer.html")

print(m.to_html()) # markdown-exec: hide
```

**`hover_fields`** picks properties to show on mouse-over. **`highlight`** defines the style change on hover. `data` can be a dict, a JSON string, or a file `Path`.

## Escape hatch

Need something mapyta doesn't wrap? The underlying Folium `Map` object is always accessible via the `folium_map` property.

```python exec="true" html="true" source="tabbed-right"
import folium
from mapyta import Map

m = Map(title="Custom Folium")
folium_map = m.folium_map

# Add anything Folium supports directly
folium.CircleMarker([52.0906, 5.1214], radius=50, color="red", tooltip="Dom Tower").add_to(folium_map)

m.to_html("custom.html")

print(m.to_html()) # markdown-exec: hide
```

This gives you full access to Folium's API for plugins, custom JavaScript, or anything else not yet exposed by mapyta.
