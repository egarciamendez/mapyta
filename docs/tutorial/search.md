# Search Control

`add_search_control()` adds a search box that lets users type a name and center straight to the matching feature. It
works on markers, GeoJSON layers, choropleth regions, and clusters, no setup required.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map

m = Map(title="City Finder")
# Each city is marked at its central station
m.add_point(Point(4.9008, 52.3791), marker="🏙️", caption="Amsterdam")
m.add_point(Point(5.1089, 52.0908), marker="🏙️", caption="Utrecht")
m.add_point(Point(4.4665, 51.9243), marker="🏙️", caption="Rotterdam")
m.add_point(Point(4.3245, 52.0809), marker="🏙️", caption="Den Haag")
m.add_point(Point(5.4798, 51.4430), marker="🏙️", caption="Eindhoven")

m.add_search_control(placeholder="Find city...")

m.to_html("cities.html")

print(m.to_html())  # markdown-exec: hide
```

Type a city name and press Enter, the map centers and highlight briefly to the matching marker.

## How it works

Calling `add_search_control()` with no arguments tells mapyta to search **all features** added so far. The search label
is inferred automatically from each feature's properties in this priority order:

`caption` → `label` → `text` → `name` → `title` → first string property found

So for `add_point(..., caption="Amsterdam")` the caption is picked up automatically. For GeoJSON features with a
`"name"` property, those are used. If no known key matches, the first non-empty string value in the properties dict is
used as a fallback.

!!! tip "Override the inferred label"

    Pass `property_name` to tell mapyta exactly which property to use:

    ```python
    m.add_search_control(property_name="gemeente")
    ```

## Searching GeoJSON features

When your features come from `add_geojson()`, `add_search_control()` still works with no arguments, it picks up `"name"`
or whatever string property is present:

```python exec="true" html="true" source="tabbed-right"
from mapyta import Map

geojson = {
    "type": "FeatureCollection",
    "features": [
        {"type": "Feature", "properties": {"naam": "Amsterdam", "code": "0363"},
         "geometry": {"type": "Point", "coordinates": [4.9008, 52.3791]}},
        {"type": "Feature", "properties": {"naam": "Utrecht", "code": "0344"},
         "geometry": {"type": "Point", "coordinates": [5.1089, 52.0908]}},
        {"type": "Feature", "properties": {"naam": "Rotterdam", "code": "0599"},
         "geometry": {"type": "Point", "coordinates": [4.4665, 51.9243]}},
        {"type": "Feature", "properties": {"naam": "Den Haag", "code": "0518"},
         "geometry": {"type": "Point", "coordinates": [4.3245, 52.0809]}},
    ],
}

m = Map(title="Gemeenten")
m.add_geojson(geojson, hover_fields=["naam", "code"])
m.add_search_control(placeholder="Zoek gemeente...")

print(m.to_html())  # markdown-exec: hide
```

## Searching a choropleth

For polygon layers like choropleths, put the layer in a named feature group, then pass `layer_name`, `property_name`,
and `geom_type="Polygon"` so the map fits the polygon bounds on match:

```python exec="true" html="true" source="tabbed-right"
import requests
from mapyta import Map

# The ten districts (wijken) of Utrecht with their population on 1 January 2024, from CBS
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-districts.geojson"
geojson = requests.get(URL, timeout=30).json()

m = Map(title="District Finder")

m.create_feature_group("Districts")
m.add_choropleth(
    geojson_data=geojson,
    value_column="density",
    key_on="feature.properties.name",
    legend_name="Residents per km²",
    hover_fields=["name", "population", "density"],
)
m.reset_target()

m.add_search_control(
    layer_name="Districts",
    property_name="name",
    placeholder="Find district...",
    zoom=14,
    geom_type="Polygon",
)

print(m.to_html())  # markdown-exec: hide
```

`layer_name` must match the name passed to `create_feature_group()`. Use `geom_type="Polygon"` whenever the features are
polygons, it makes the view fit to the polygon bounds rather than centering to a single point.

## Searching by tooltip or popup

When your markers have descriptive tooltips but no captions, pass `property_name="tooltip"` (or `"popup"`) to search
that field directly:

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map

m = Map(title="Amsterdam Attractions")
m.add_point(Point(4.8854, 52.3599), marker="🏛️", tooltip="Rijksmuseum, Dutch Golden Age paintings and applied arts")
m.add_point(Point(4.8813, 52.3579), marker="🎨", tooltip="Van Gogh Museum, world's largest Van Gogh collection")
m.add_point(Point(4.8843, 52.3749), marker="📖", tooltip="Anne Frank House, wartime hiding place and museum")
m.add_point(Point(4.8909, 52.3732), marker="🏙️", tooltip="Royal Palace Amsterdam, official residence of the King")
m.add_point(Point(4.8835, 52.3745), marker="⛪", tooltip="Westerkerk, tallest church tower in Amsterdam")

m.add_search_control(property_name="tooltip", placeholder="Search attractions...")

print(m.to_html())  # markdown-exec: hide
```

The search runs against the raw tooltip string. Because matching is substring-based, typing `"museum"` already narrows
the list before you finish typing.

!!! note

    The tooltip value stored internally is the raw string you pass, including any Markdown syntax. So `tooltip="**Rijksmuseum**"` is stored as `"**Rijksmuseum**"`. Substring search still works, but the stars will appear as literal characters in the dropdown suggestions.

## Multiple matches

When more than one feature matches what you typed, the search control shows a dropdown of all results. The user picks
the one they want and the map centers to it.

This works automatically, no extra configuration needed. Here's an example where typing `"park"` returns five results at
once:

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map

m = Map(title="Amsterdam Parks")
m.add_point(Point(4.8667, 52.3578), marker="🌳", caption="Vondelpark")
m.add_point(Point(4.8466, 52.3638), marker="🌳", caption="Rembrandtpark")
m.add_point(Point(4.9204, 52.3602), marker="🌳", caption="Oosterpark")
m.add_point(Point(4.9505, 52.3614), marker="🌳", caption="Flevopark")
m.add_point(Point(4.8708, 52.3871), marker="🌳", caption="Westerpark")

m.add_search_control(placeholder="Find a park...")

print(m.to_html())  # markdown-exec: hide
```

Type `"park"` in the search box, a dropdown lists all five matches. Select one to center the map to it.

## Filtering instead of finding

The search control finds one feature and flies to it, leaving the rest of the map where it was. When the question is
not *where is this one* but *which of these belong together*, use `add_filter_control()` instead: it takes the map down
to the markers matching what you type, and brings them back when you clear the box.

It filters the bulk layers of [`add_points()`](markers.md#many-points-at-once), which is where the scale that makes filtering worth having
comes from.

```python exec="true" html="true" source="tabbed-right"
import requests
from shapely.geometry import shape
from mapyta import Map

# The cone penetration tests in the centre of Utrecht, from the BRO (Basisregistratie Ondergrond)
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-cpts.geojson"
cpts = requests.get(URL, timeout=30).json()["features"]

names = [cpt["properties"]["bro_id"] for cpt in cpts]
years = [cpt["properties"]["date"][:4] for cpt in cpts]

m = Map(title="Soundings by year")
m.add_points(
    [shape(cpt["geometry"]) for cpt in cpts],
    marker="triangle-bottom",
    captions=names,
    search_texts=[f"{name} {year}" for name, year in zip(names, years, strict=True)],
    min_zoom_caption=17,
)
m.add_filter_control(placeholder="Sounding or year...")

print(m.to_html())  # markdown-exec: hide
```

Type `"2023"` and only the soundings made in that year remain, though no caption on the map says so. That is what
`search_texts` is for: a point is matched on it rather than on what it displays, so it can be reached by the year it was
made in, the project it belongs to, a client reference, or any other name the map has no room for. A point without one is matched on its caption, which is why the
box works with no extra arguments at all.

Matching is case-insensitive and substring-based, so a partial name narrows the map as you type.

!!! note

    A cluster bubble recounts to what is left of it, so the numbers on the map keep agreeing with the filter rather
    than with the underlying data.

### Filter parameters

| Parameter     | Default       | Description                                                                   |
|---------------|---------------|-------------------------------------------------------------------------------|
| `placeholder` | `"Filter..."` | Placeholder text in the empty box.                                            |
| `position`    | `"topleft"`   | Control position: `"topleft"`, `"topright"`, `"bottomleft"`, `"bottomright"`. |
| `label`       | `None`        | Optional caption rendered above the box.                                      |
| `inline`      | `False`       | Put the box on the row of the corner's first control, not below it.           |

## Parameters

| Parameter       | Default       | Description                                                                   |
|-----------------|---------------|-------------------------------------------------------------------------------|
| `layer_name`    | `None`        | Feature group to search. `None` searches all features on the map.             |
| `property_name` | `None`        | GeoJSON property to use as the search label. Auto-inferred when `None`.       |
| `placeholder`   | `"Search..."` | Placeholder text in the search input box.                                     |
| `position`      | `"topright"`  | Control position: `"topleft"`, `"topright"`, `"bottomleft"`, `"bottomright"`. |
| `zoom`          | `None`        | Zoom level when a result is selected. Uses the map's current zoom if `None`.  |
| `geom_type`     | `"Point"`     | `"Point"` for markers and point features; `"Polygon"` for area features.      |
