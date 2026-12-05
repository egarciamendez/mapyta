# Heatmaps

For dense point data, sensor readings, incidents, GPS traces, a heatmap shows intensity patterns better than individual markers.

```python exec="true" html="true" source="tabbed-right"
import requests
from shapely.geometry import shape
from mapyta import Map, HeatmapStyle

# The national monuments (rijksmonumenten) in the centre of Utrecht, from the Rijksdienst voor het Cultureel Erfgoed
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-monuments.geojson"
monuments = requests.get(URL, timeout=30).json()["features"]
points = [shape(monument["geometry"]) for monument in monuments]

m = Map(title="Monument Density")
m.add_heatmap(
    points=points,
    style=HeatmapStyle(radius=20, blur=15, min_opacity=0.4),
)

m.to_html("heatmap.html")

print(m.to_html()) # markdown-exec: hide
```

## How it works

**`add_heatmap()`** accepts:

- A list of Shapely `Point` objects
- Raw `(lat, lon)` tuples
- `(lat, lon, intensity)` tuples to weight certain points more heavily

**`HeatmapStyle`** fields:

| Field | Default | Description |
|-------|---------|-------------|
| `radius` | 15 | Spread radius per point in pixels |
| `blur` | 10 | Blur radius in pixels |
| `min_opacity` | 0.3 | Minimum heatmap opacity |
| `max_zoom` | 18 | Zoom at which points reach full intensity |
| `gradient` | None | Custom gradient `{0.4: "blue", 0.6: "lime", 1.0: "red"}` |
