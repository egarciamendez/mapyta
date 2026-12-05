---
name: mapyta
description: Build interactive maps in Python with Mapyta. Covers markers, lines, polygons, choropleths, heatmaps and layer toggles from Shapely geometries, GeoJSON or (Geo)DataFrames, exported to standalone HTML or PNG. Use when the user asks for a map, wants to plot coordinates or geodata, mentions Mapyta, or works with Dutch RD New (EPSG 28992) coordinates.
---

# Mapyta for AI agents

Mapyta builds interactive maps (Leaflet, through Folium) from Shapely geometries. The whole public API is one class, `Map`. A map is a
standalone HTML file; PNG export is optional.

This guide is written for coding agents. It ships with the package, so it always matches the installed version: `python -m mapyta agents`.

## Install

```bash
pip install mapyta            # or: uv add mapyta
pip install "mapyta[export]"  # adds PNG export; also needs Chrome, Chromium or Edge
```

Python 3.12 or later.

## The shape of every script

```python
from shapely.geometry import LineString, Point, Polygon

from mapyta import Map

m = Map(title="Utrecht")
m.add_point(Point(5.1213, 52.0908), marker="🏛️", caption="Dom", tooltip="**Dom Tower**", popup="Built 1321-1382")
m.add_linestring(LineString([(5.1213, 52.0908), (5.1178, 52.0865)]), stroke={"color": "#e74c3c", "weight": 4})
m.add_polygon(Polygon([(5.11, 52.08), (5.13, 52.08), (5.13, 52.10), (5.11, 52.10)]), fill={"color": "#2ecc71", "opacity": 0.2})
m.to_html("utrecht.html")
```

Every `add_*` method returns the map, so calls can be chained; the one exception is `add_colorbar`, which returns the color scale.
Without a `center`, the map fits its data.

## Rules that prevent the usual mistakes

1. **Coordinates are `(x, y)`: longitude first, then latitude.** `Point(5.12, 52.09)` is Utrecht; `Point(52.09, 5.12)` is in the Indian Ocean.
   The only exceptions take `(lat, lon)` tuples and say so: `Map(center=(lat, lon))` and the tuple form of `add_heatmap`,
   `add_heatmap_with_time` and `add_text`. Shapely Points are `(lon, lat)` everywhere.
2. **Do not reproject Dutch RD New (EPSG:28992).** It is detected from the coordinate range and transformed for you: `Point(155_000, 463_000)`
   just works. For any other CRS pass `Map(source_crs="EPSG:...")`.
3. **`add_geojson`, `add_choropleth` and `add_dataframe` expect WGS84** and do not transform. Reproject a GeoDataFrame first
   (`gdf.to_crs(4326)`) or use `Map.from_geodataframe(gdf)`, which does it.
4. **Tooltips and popups are Markdown**: `tooltip="**Bold** and *italic*"`. Wrap pre-formatted HTML in `RawHTML(...)`. Captions are plain text.
5. **Styles are dataclasses or plain dicts**, interchangeably: `stroke=StrokeStyle(color="red", weight=2)` equals
   `stroke={"color": "red", "weight": 2}`. Marker and caption styles are CSS dicts: `marker_style={"font-size": "24px", "color": "green"}`.
6. **Many points go through `add_points`, not a loop over `add_point`.** One call writes one compact layer. Above a few thousand points add
   `cluster=ClusterStyle()`.
7. **Feature groups are stateful.** After `create_feature_group("Name")`, every `add_*` call lands in that group until the next
   `create_feature_group`, `set_feature_group` or `reset_target()`. Call `add_layer_control()` once, at the end.
8. **PNG export needs the `export` extra and a browser.** Prefer `to_html` unless an image was asked for.
9. **Do not reach for Folium first.** `m.folium_map` is the escape hatch for what Mapyta does not offer, not the starting point.

## API at a glance

| Goal | Call |
|------|------|
| One marker | `add_point(point, marker=, caption=, tooltip=, popup=, marker_style=, min_zoom=)` |
| Many markers | `add_points(points, marker=, captions=, colors=, tooltips=, popups=, name=, cluster=)` |
| Fixed-size circle | `add_circle(point, style=CircleStyle(radius=, stroke=, fill=))` |
| Line | `add_linestring(line, stroke=, tooltip=, popup=)` |
| Polygon | `add_polygon(polygon, stroke=, fill=, tooltip=, popup=)` |
| Any Shapely geometry | `add_geometry(geom, ...)`, which dispatches on the type, multi-geometries included |
| GeoJSON dict, string or file | `add_geojson(data, hover_fields=, style=, highlight=)` |
| Pandas or Polars frame with a WKT column | `add_dataframe(df, geometry_col="geometry", hover_fields=)` |
| GeoDataFrame | `Map.from_geodataframe(gdf, hover_columns=, popup_columns=, color_column=, colors=, legend_name=)` |
| Areas colored by a value | `add_choropleth(geojson, value_column=, key_on="feature.properties.<unique>", colors=, legend_name=, hover_fields=)` |
| Density | `add_heatmap(points, style=HeatmapStyle(radius=, blur=))` |
| Text without a marker | `add_text(point, text, style=)` |
| Legend of named colors | `add_legend([(color, label), ...], title=)` |
| Color scale legend | `add_colorbar(colors, vmin, vmax, legend_name)` |
| Toggleable layers | `create_feature_group(name)`, then `add_*`, then `add_layer_control()` |
| One-of-many layers | `add_layer_dropdown()` instead of `add_layer_control()` |
| Find a feature | `add_search_control()`; hide non-matching markers with `add_filter_control()` |
| Hide until zoomed in | `min_zoom=` on most `add_*` methods |
| Animation | `add_ant_path`, `add_heatmap_with_time`, `add_timestamped_geojson` |
| Let the reader draw | `enable_draw(tools=["polygon", "marker"], on_submit=)` |
| Extra basemap | `add_tile_layer(name)` |
| Combine two maps | `m1 + m2` |

Output: `to_html(path)` writes a file and `to_html()` returns the HTML string. `to_image(path)`, `to_bytesio()` and `await to_image_async()`
render a PNG and need the `export` extra. `to_geojson()` returns the features on the map as a FeatureCollection (animated heatmaps are not included). In a notebook, leave
the map as the last expression of a cell to display it.

## Map configuration

```python
from mapyta import Map, MapConfig

m = Map(
    center=(52.37, 4.90),  # (lat, lon); omit to fit the data
    title="Amsterdam",
    config=MapConfig(tile_layer="esri_satellite", zoom_start=13, fullscreen=True, measure_control=True, home_button=True),
)
```

Basemaps without an account: `openstreetmap` (default), `esri_satellite`, `esri_topo`, `esri_streets`, `esri_gray`, `esri_ocean`, `opentopomap`,
and for the Netherlands `kadaster_brt`, `kadaster_luchtfoto`, `kadaster_grijs`. The `cartodb_*` keys need `MapConfig(carto_api_key=...)`, and
the `stamen_*` and `stadia_*` keys a Stadia Maps account. A list of keys gives the reader a choice; add `add_layer_control()` to show it.

Markers: an emoji (`"📍"`), a Font Awesome 6 name (`"fa-house"`) or a Glyphicon name (`"home"`). The default is a down arrow.

Palettes for `colors=`: `ylrd` (default), `blues`, `greens`, `reds`, `purples`, `oranges`, `viridis`, `plasma`, `spectral`, `rdylgn`, or a
list of CSS colors from low to high.

## Recipes

Many points from a table, colored by category, with a legend:

```python
from shapely.geometry import Point

from mapyta import ClusterStyle, Map

rows = [("CPT-01", 155_000, 463_000, "done"), ("CPT-02", 155_400, 463_250, "planned")]  # RD New, detected automatically
color = {"done": "#27ae60", "planned": "#e67e22"}

m = Map(title="Soundings")
m.add_points(
    [Point(x, y) for _, x, y, _ in rows],
    marker="triangle-bottom",
    captions=[name for name, *_ in rows],
    colors=[color[status] for *_, status in rows],
    tooltips=[f"**{name}**: {status}" for name, _, _, status in rows],
    cluster=ClusterStyle(disable_at_zoom=15),
)
m.add_legend([(c, label) for label, c in color.items()], title="Status")
m.to_html("soundings.html")
```

Choropleth from GeoJSON, numeric or categorical:

```python
from mapyta import Map

geojson = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "properties": {"name": "West", "score": 74},
            "geometry": {"type": "Polygon", "coordinates": [[[4.84, 52.36], [4.88, 52.36], [4.88, 52.38], [4.84, 52.38], [4.84, 52.36]]]},
        },
        {
            "type": "Feature",
            "properties": {"name": "Centrum", "score": 92},
            "geometry": {"type": "Polygon", "coordinates": [[[4.88, 52.36], [4.92, 52.36], [4.92, 52.38], [4.88, 52.38], [4.88, 52.36]]]},
        },
    ],
}

m = Map(title="Score per district")
m.add_choropleth(geojson, value_column="score", key_on="feature.properties.name", colors="blues", legend_name="Score", hover_fields=["name", "score"])
m.to_html("districts.html")
```

`key_on` must point at a property that is unique per feature. String values in `value_column` give one color per category.

Toggleable layers:

```python
from shapely.geometry import Point

from mapyta import Map

m = Map(title="Utrecht")
m.create_feature_group("Museums")
m.add_point(Point(5.1178, 52.0865), marker="🖼️", tooltip="**Centraal Museum**")
m.create_feature_group("Parks", show=False)  # hidden until ticked
m.add_point(Point(5.1248, 52.0855), marker="🌳", tooltip="**Wilhelminapark**")
m.reset_target()
m.add_layer_control(collapsed=False)
m.to_html("layers.html")
```

A GeoDataFrame in any CRS:

```python
import geopandas as gpd
from shapely.geometry import Point

from mapyta import Map

gdf = gpd.GeoDataFrame({"name": ["A", "B"], "depth": [12.5, 30.0]}, geometry=[Point(155_000, 463_000), Point(155_400, 463_250)], crs="EPSG:28992")
m = Map.from_geodataframe(gdf, hover_columns=["name", "depth"], color_column="depth", legend_name="Depth [m]")
m.to_html("boreholes.html")
```

## Before you finish

- Run the script and check that the HTML file exists; a map that renders empty usually has swapped coordinates or an unprojected CRS.
- Give the user the path of the file. It opens in any browser and needs no server.
- Keep the data loading and the map building in the user's own script; Mapyta has no project structure to follow.

## More

- Documentation: https://egarciamendez.github.io/mapyta
- Whole documentation as one file: https://egarciamendez.github.io/mapyta/llms-full.txt
- Without writing code: the Mapyta MCP server (`pip install "mapyta[mcp]"`, command `mapyta-mcp`) builds a map from a declarative specification.
