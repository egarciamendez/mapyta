# Choropleth Maps

A "choropleth" is a map where areas are shaded by a numeric value, think population density, liveability scores, or soil classifications. Map builds one from a GeoJSON FeatureCollection and a value column.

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

m.to_html("choropleth.html")

print(m.to_html()) # markdown-exec: hide
```

## How it works

**`value_column`** tells Map which GeoJSON property holds the numeric value.

**`key_on`** is the dot-path to the join key inside each feature (Folium convention). For properties it's always `"feature.properties.<key>"`.

If you don't pass `values` explicitly, Map reads them straight from the GeoJSON properties, which is usually what you want.

**`hover_fields`** turns property keys into a tooltip table on mouse-over.

!!! tip "Multiple ways to pass GeoJSON"

    `geojson_data` accepts a dict, a JSON string, or a `Path` to a `.geojson` file, Map handles all three.

## Custom color palettes

By default choropleths use a yellow-to-red gradient (`"ylrd"`). Pass a named palette or a list of hex colors to the `colors` parameter:

```python exec="true" html="true" source="tabbed-right"
import requests
from mapyta import Map

# The ten districts (wijken) of Utrecht with their population on 1 January 2024, from CBS
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-districts.geojson"
geojson = requests.get(URL, timeout=30).json()

m = Map(title="Population Density — Blues palette")
m.add_choropleth(
    geojson_data=geojson,
    value_column="density",
    key_on="feature.properties.name",
    legend_name="Residents per km²",
    hover_fields=["name", "population", "density"],
    fill_opacity=0.7,
    colors="blues",
)

print(m.to_html())  # markdown-exec: hide
```

You can also pass a custom list of hex colors (ordered from low to high values):

```python exec="true" html="true" source="tabbed-right"
import requests
from mapyta import Map

# The ten districts (wijken) of Utrecht with their population on 1 January 2024, from CBS
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-districts.geojson"
geojson = requests.get(URL, timeout=30).json()

m = Map(title="Population Density — Custom colors")
m.add_choropleth(
    geojson_data=geojson,
    value_column="density",
    key_on="feature.properties.name",
    legend_name="Residents per km²",
    hover_fields=["name", "population", "density"],
    fill_opacity=0.7,
    colors=["#f7fbff", "#6baed6", "#084594"],
)

print(m.to_html())  # markdown-exec: hide
```

All available palette names are exposed in `mapyta.PALETTES`:

```python exec="true" result="ansi" source="tabbed-right"
from mapyta import PALETTES

print(list(PALETTES.keys()))
```

The same `colors` parameter works on `Map.from_geodataframe()` when using `color_column`.

## Categorical data

If your values are string categories (land use type, municipality class, etc.), set `categorical=True` or pass string values and mapyta auto-detects them. Each unique category gets a distinct color from the palette, and the legend is a [swatch per category](#categorical-legend) rather than a colorbar, so it names the categories instead of numbering them:

```python exec="true" html="true" source="tabbed-right"
import requests
from mapyta import Map

# The ten districts (wijken) of Utrecht with their population on 1 January 2024, from CBS
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-districts.geojson"
geojson = requests.get(URL, timeout=30).json()

m = Map(title="Urbanity")
m.add_choropleth(
    geojson_data=geojson,
    value_column="urbanity",
    key_on="feature.properties.name",
    legend_name="Urbanity",
    hover_fields=["name", "urbanity"],
    colors="spectral",
)

print(m.to_html())  # markdown-exec: hide
```

## Standalone colorbar legend

`add_choropleth` draws its own legend, but sometimes you colour features by hand, for example `add_circle` or `add_point` markers whose fill comes from a per-feature value, and still want a shared color scale. `add_colorbar()` adds that legend on its own.

Unlike the other `add_*` methods, it returns the **colormap** rather than the map. The colormap is callable: `colormap(value)` gives back the hex color for that value, so your markers stay consistent with the legend without you rebuilding the scale.

```python exec="true" html="true" source="tabbed-right"
import requests
from shapely.geometry import shape
from mapyta import Map, CircleStyle, StrokeStyle, FillStyle

# The cone penetration tests in the centre of Utrecht, from the BRO (Basisregistratie Ondergrond)
URL = "https://raw.githubusercontent.com/egarciamendez/mapyta/main/docs/_data/utrecht-cpts.geojson"
cpts = requests.get(URL, timeout=30).json()["features"]
recent = [cpt for cpt in cpts if cpt["properties"]["date"] >= "2020"]

m = Map(title="Cone penetration tests since 2020")

# Returns the colormap (not the map). Call it to colour each marker.
colormap = m.add_colorbar(colors="blues", vmin=0, vmax=40, legend_name="Final depth (m)")

for cpt in recent:
    depth = cpt["properties"]["final_depth"]
    m.add_circle(
        point=shape(cpt["geometry"]),
        tooltip=f"{depth} m",
        style=CircleStyle(
            radius=7,
            stroke=StrokeStyle(color="#333", weight=1),
            fill=FillStyle(color=colormap(depth), opacity=0.9),
        ),
    )

m.to_html("colorbar.html")

print(m.to_html())  # markdown-exec: hide
```

### How it works

**`colors`**, **`vmin`**, **`vmax`** define the scale exactly like `add_choropleth`: a [palette name](#custom-color-palettes), a list of hex colors (low → high), or `None` for the default `"ylrd"` ramp, mapped across the `vmin`–`vmax` range.

**`legend_name`** is the caption above the bar. Plain strings are HTML-escaped and shown literally; wrap the text in `RawHTML` to render inline markup such as `<sub>` or `<sup>`:

```python
from mapyta import RawHTML

m.add_colorbar(colors="viridis", vmin=0, vmax=50, legend_name=RawHTML("R<sub>c;cal</sub>"))
```

The legend is a vertical gradient bar pinned to the right edge of the map, starting below whatever controls sit in the top-right corner, with five evenly spaced ticks running high → low. Ticks show a plain integer when whole, otherwise two decimals. `add_choropleth` and `from_geodataframe` draw the same bar for their continuous scales, so every legend on a map matches — and because it is plain HTML rather than a Leaflet control, it survives `to_image()`, which hides the map controls by default and hands the legend the full height back.

!!! tip "Reuse the same scale everywhere"

    Because `colormap` is just a callable, you can pass `colormap(value)` to any styled feature, circles, polygons (`add_polygon`), or DataFrame rows, so every layer on the map reads against one legend.

## Categorical legend

`add_colorbar()` explains a continuous scale. When features fall into named classes instead, a status, a material, an owner, `add_legend()` draws one colour swatch per class. A [categorical choropleth](#categorical-data) draws this legend for you; call `add_legend()` yourself when you coloured the features by hand:

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map, CircleStyle, StrokeStyle, FillStyle

KINDS = [
    ("#8e44ad", "Museum"),
    ("#27ae60", "Park"),
    ("#2980b9", "Station"),
    ("#c0392b", "Landmark"),
]

# Each place carries the index of its kind.
places = [
    (5.1260, 52.0838, 0),  # Centraal Museum
    (5.1311, 52.0880, 0),  # Spoorwegmuseum
    (5.1475, 52.0853, 0),  # Rietveld Schröder House
    (5.1407, 52.0879, 1),  # Wilhelminapark
    (5.1270, 52.1005, 1),  # Griftpark
    (5.1089, 52.0908, 2),  # Utrecht Centraal
    (5.1214, 52.0906, 3),  # Dom Tower
]

m = Map(title="Places in Utrecht")

for lon, lat, kind in places:
    color, label = KINDS[kind]
    m.add_circle(
        point=Point(lon, lat),
        tooltip=label,
        style=CircleStyle(
            radius=10,
            stroke=StrokeStyle(color="#333", weight=1),
            fill=FillStyle(color=color, opacity=1.0),
        ),
    )

m.add_legend(entries=KINDS, title="Kind")

print(m.to_html())  # markdown-exec: hide
```

### How it works

**`entries`** is a list of `(color, label)` pairs, drawn top to bottom in the order you give them. Nothing links them to the features on the map, so pass the same colors you used to style those features. Plain-string labels are HTML-escaped and shown literally; wrap one in `RawHTML` to render inline markup such as `<sub>`.

**`title`** is the heading above the swatches, escaped the same way. Leave it out for an unlabelled legend.

**`position`** pins the card to `"topleft"`, `"topright"`, `"bottomleft"` or `"bottomright"`. The default `"bottomright"` stays clear of the map title and the bottom-left coordinate readout; in a top corner the card starts below the controls that corner holds. The legend never intercepts mouse events, so panning and zooming still work over it.

!!! tip "Filtering as well as explaining"

    A legend explains the colors but cannot switch classes off. Put each class in its own [feature group](layers.md) and add `add_layer_control()` alongside the legend: readers then get both the color key and a "show only museums" filter.
