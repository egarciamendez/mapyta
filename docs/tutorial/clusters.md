# Marker Clusters

When you have hundreds of markers, the map becomes unreadable at low zoom. Marker clusters group nearby points into numbered bubbles that expand as you zoom in.

```python exec="true" html="true" source="tabbed-right"
import requests
from shapely.geometry import shape
from mapyta import Map

# The national monuments (rijksmonumenten) in the centre of Utrecht, from the Rijksdienst voor het Cultureel Erfgoed
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-monuments.geojson"
monuments = requests.get(URL, timeout=30).json()["features"]

# Leave out the houses: churches, bridges, almshouses and the like remain
landmarks = [monument for monument in monuments if monument["properties"]["category"] != "Woningen en woningbouwcomplexen"]

points = [shape(monument["geometry"]) for monument in landmarks]
labels = ["🏛️"] * len(landmarks)
tooltips = [f"**{monument['properties']['type']}**\nRijksmonument {monument['properties']['number']}" for monument in landmarks]

m = Map(title="Utrecht Monuments")
m.add_marker_cluster(points=points, labels=labels, tooltips=tooltips, name="Monuments")

m.to_html("clusters.html")

print(m.to_html()) # markdown-exec: hide
```

At low zoom you'll see cluster bubbles with counts. Zoom in and they split into individual 🏛️ markers.

## Parameters

| Parameter | Description |
|-----------|-------------|
| `points` | List of Shapely `Point` objects |
| `labels` | Marker text per point (emoji, text, or FA icon name) |
| `tooltips` | Markdown tooltip per point |
| `popups` | Markdown popup per point |
| `captions` | Text label below each marker |
| `marker_style` | CSS dict applied to all markers |
| `caption_style` | CSS dict for captions |
| `name` | Cluster group name |
| `min_zoom` | Zoom level at which markers appear individually |
| `popup_style` | `PopupStyle` or dict for popup dimensions |
