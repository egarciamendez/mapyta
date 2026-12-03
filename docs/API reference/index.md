# API reference

This section documents every public module of Mapyta, generated from the docstrings in the source code. The main entry point is the
[`Map`](mapyta/map.md) class. The package also exports its configuration types, such as [`MapConfig`](mapyta/config.md) and the style
classes, and helpers such as [`RawHTML`](mapyta/markdown.md).

| Module | Contents |
|:-------|:---------|
| [`mapyta.map`](mapyta/map.md) | The `Map` class: build, style and export interactive maps |
| [`mapyta.config`](mapyta/config.md) | Configuration dataclasses such as `MapConfig`, `StrokeStyle` and `FillStyle` |
| [`mapyta.coordinates`](mapyta/coordinates.md) | Coordinate system detection and transformation to WGS84 |
| [`mapyta.dataframe`](mapyta/dataframe.md) | Conversion of Pandas and Polars DataFrames to GeoJSON |
| [`mapyta.export`](mapyta/export.md) | HTML, PNG and SVG export |
| [`mapyta.geojson`](mapyta/geojson.md) | Loading GeoJSON from dicts, files and strings |
| [`mapyta.markdown`](mapyta/markdown.md) | Markdown to HTML conversion for tooltips and popups |
| [`mapyta.markers`](mapyta/markers.md) | Marker icons from emoji, text and strings |
| [`mapyta.mouse_position`](mapyta/mouse_position.md) | Cursor coordinates in a projected CRS such as RD New |
| [`mapyta.style`](mapyta/style.md) | Style resolution helpers |
| [`mapyta.tiles`](mapyta/tiles.md) | Tile provider definitions |

Use the navigation on the left to browse all modules.
