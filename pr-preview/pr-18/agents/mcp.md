# MCP server

The Mapyta MCP server lets an AI agent build a map without writing Python. The agent sends one declarative specification, the layers and
how the map is framed, and the server writes a standalone HTML file. [MCP](https://modelcontextprotocol.io) (Model Context Protocol) is the
standard through which chat apps and coding agents call tools like this one.

!!! tip "Writing Python anyway?"

    A coding agent that works in your project does not need this server. Give it the [agent guide](index.md#agent-instructions) and it
    writes Mapyta code you can read, change and commit.

## Install

The server is part of the package, behind the `mcp` extra. With [uv](https://docs.astral.sh/uv/) installed there is nothing to install by
hand: the client starts the server with `uvx`, which fetches it on first use.

!!! tip "Let your agent do it"

    A coding agent can add the server itself. Paste this prompt:

    ```text
    Add the Mapyta MCP server to your MCP configuration for this project.

    It is a local stdio server, started with this command:

        uvx --from "mapyta[mcp]" mapyta-mcp

    If you do not start MCP servers in this project's folder, append `--root`
    followed by the absolute path of this folder, so the server can read my
    data files and write maps here.

    When the server is connected, call its `list_map_options` tool to check
    that it works, then tell me what I can ask you to map. If I have to
    restart or approve something first, tell me exactly what.
    ```

Or add it by hand:

=== "Claude Code"

    ```bash
    claude mcp add mapyta -- uvx --from "mapyta[mcp]" mapyta-mcp
    ```

=== "Claude Desktop"

    Add the server to `claude_desktop_config.json` (Settings → Developer → Edit Config). Claude Desktop does not start servers in a
    project folder, so name the folder that holds your data with `--root`:

    ```json
    {
      "mcpServers": {
        "mapyta": {
          "command": "uvx",
          "args": ["--from", "mapyta[mcp]", "mapyta-mcp", "--root", "/path/to/your/folder"]
        }
      }
    }
    ```

=== "Cursor"

    Add the server to `.cursor/mcp.json` in your project:

    ```json
    {
      "mcpServers": {
        "mapyta": {
          "command": "uvx",
          "args": ["--from", "mapyta[mcp]", "mapyta-mcp"]
        }
      }
    }
    ```

=== "VS Code"

    Add the server to `.vscode/mcp.json` in your project:

    ```json
    {
      "servers": {
        "mapyta": {
          "type": "stdio",
          "command": "uvx",
          "args": ["--from", "mapyta[mcp]", "mapyta-mcp"]
        }
      }
    }
    ```

=== "Without uv"

    Install the extra into an environment and point your client at the command it provides:

    ```bash
    pip install "mapyta[mcp]"
    mapyta-mcp --root /path/to/your/folder
    ```

    `python -m mapyta mcp` starts the same server.

The server speaks MCP over stdio, so any client that can start a local server can use it.

### PNG output

To let the agent see the map it made, install the `export` extra as well and have Chrome, Chromium or Edge on the machine:

```bash
uvx --from "mapyta[mcp,export]" mapyta-mcp
```

Without it the server still writes the HTML map and says that no image was made.

## The working directory

The server reads data files from one folder and writes maps into that same folder, and nowhere else. A path that leaves it is refused, and
an existing file is only overwritten when it is a map or an image this server made earlier.

The folder is, in this order: the `--root` argument, the `MAPYTA_MCP_ROOT` environment variable, or the directory the client starts the
server in, which for coding agents and editors is your project.

The server downloads no data from the internet. The map it writes loads its background tiles in the browser, as every Mapyta map does;
when a PNG is asked for, the headless browser on the server's machine loads those tiles too.

## What to ask

Once the server is connected, ask for a map in your own words:

- *"Put these five addresses on a map and label them."*
- *"Make a map of `boreholes.csv`, colored by the `status` column, with a legend."*
- *"Color the municipalities in `gemeenten.gpkg` by population density, on a satellite background."*

## Tools

| Tool | Purpose |
|------|---------|
| `create_map` | Build a map from a specification and write it as HTML, optionally with a PNG |
| `inspect_data_file` | Describe a data file: feature count, geometry types, bounds, and every column with an example value |
| `list_map_options` | List the basemaps and color palettes, the working directory, and whether PNG output is available |

Every call to `create_map` writes a complete map. To change a map, the agent sends the full specification again.

The reply names the HTML file, summarises each layer and states the extent of the map in longitude and latitude. That last line is
how an agent notices swapped coordinates or a wrong CRS without having to look at the map.

### An example

This is a specification as an agent sends it, and the map the server builds from it:

```python
from pathlib import Path

from mapyta.mcp.builder import build_map
from mapyta.mcp.spec import MapSpec

spec = {
    "title": "Utrecht",
    "layers": [
        {
            "type": "markers",
            "group": "Museums",
            "marker": "🏛️",
            "points": [
                {"x": 5.1260, "y": 52.0838, "caption": "Centraal Museum", "tooltip": "**Centraal Museum**"},
                {"x": 5.1311, "y": 52.0880, "caption": "Spoorwegmuseum", "tooltip": "**Spoorwegmuseum**"},
            ],
        },
        {
            "type": "shapes",
            "group": "Walk",
            "stroke": {"color": "#e74c3c", "weight": 4, "dash_array": "6 8"},
            "shapes": [
                {
                    "wkt": "LINESTRING (5.1263 52.0841, 5.1278 52.0847, 5.1284 52.0843, 5.1301 52.0852, 5.1294 52.0866, 5.1304 52.0868, 5.1302 52.0882)",
                    "tooltip": "A short walk",
                }
            ],
        },
        {
            "type": "shapes",
            "fill": {"color": "#2ecc71", "opacity": 0.25},
            "stroke": {"color": "#27ae60", "weight": 2},
            # RD New coordinates are detected and transformed
            "shapes": [
                {
                    "wkt": "POLYGON ((138159 455349, 138214 455442, 138225 455551, 138136 455870, 137965 455557, 137993 455323, 138050 455286, 138159 455349))",
                    "tooltip": "Wilhelminapark",
                }
            ],
        },
    ],
    "legend": {"entries": [{"color": "#e74c3c", "label": "Walk"}, {"color": "#2ecc71", "label": "Park"}]},
}

m, layers, notes = build_map(MapSpec.model_validate(spec), root=Path.cwd())

```

### The specification

Coordinates are always `x` before `y`: longitude then latitude, or easting then northing. Dutch RD New (EPSG:28992) is detected
automatically; any other CRS is named in `source_crs`. Tooltips and popups accept Markdown.

Small data goes inline. Larger data is passed as a file, so it never has to pass through the model: GeoJSON, CSV (with `x`/`y`,
`lon`/`lat` or WKT columns), GeoPackage, Shapefile, FlatGeobuf, KML, GPX and GML are read, in whatever CRS they are stored. CSV files may be
separated by commas, semicolons or tabs, and in a semicolon or tab separated file numbers written with a decimal comma (`155000,5`) are
read as numbers.

Markers read from a file can be colored by a category: `color_by` names the column, every value gets its own color and the map gets a
legend. The column can hold at most 12 different values; more than that is refused. `color_map` picks the color of a value yourself.

The tables below are generated from the server's own schema.

#### The map

| Field | Type | Description |
|-------|------|-------------|
| `layers` *(required)* | `list of layers` | What to draw, bottom layer first. |
| `title` | `str \| None` | Title shown at the top of the map. |
| `output` | `str` | HTML file to write, relative to the server's working directory. |
| `png` | `bool` | Also render a PNG and return it as an image. Needs the 'export' extra and Chrome. |
| `basemap` | `basemap key, or a list of them` | Background map. A list gives the reader a choice. See list_map_options. |
| `source_crs` | `str \| None` | CRS of all inline coordinates, e.g. 'EPSG:28992'. When omitted, Dutch RD New is detected and anything else is read as WGS84. |
| `center` | `Center \| None` | Map center. The map fits its data when omitted. |
| `zoom` | `int \| None` | Initial zoom level, from 0 (the world) to 19 (a building). Only used together with center. |
| `legend` | `Legend \| None` | A legend of named colors, for the colors of markers and shapes. |
| `layer_control` | `bool \| None` | Show the layer toggle. On by default when the map has groups or several basemaps. |
| `fullscreen` | `bool` | Add a fullscreen button. |
| `minimap` | `bool` | Add an overview inset. |
| `measure_control` | `bool` | Add a distance and area measuring tool. |
| `home_button` | `bool` | Add a button that returns to the opening view. |

#### Layer `markers`

Markers, given inline or read from a file with point geometries. Selected with `"type": "markers"`.

| Field | Type | Description |
|-------|------|-------------|
| `group` | `str \| None` | Name of a toggleable group. Layers that share a group are switched on and off together in the layer control. |
| `points` | `list[MarkerPoint] \| None` | Inline markers. Use this or 'file'. |
| `file` | `FileSource \| None` | Read the markers from a file. Use this or 'points'. |
| `crs` | `str \| None` | CRS of the inline points. Defaults to the map's source_crs. |
| `caption_column` | `str \| None` | File only: column shown below each marker. |
| `tooltip_column` | `str \| None` | File only: column shown on hover. |
| `popup_column` | `str \| None` | File only: column shown on click. |
| `color_column` | `str \| None` | File only: column with a CSS color per marker. |
| `color_by` | `str \| None` | File only: column with a category per marker, e.g. a status. Each of at most 12 values gets a color, with a legend. |
| `color_map` | `dict[str, str] \| None` | With color_by: the CSS color of a value, e.g. {'gereed': '#27ae60'}. Values left out get a color from a default palette. |
| `marker` | `str \| None` | Symbol for every marker: an emoji ('📍'), a Font Awesome name ('fa-house') or a Glyphicon name ('home'). |
| `cluster` | `bool` | Group nearby markers into bubbles. Turn on above a few thousand markers. |
| `name` | `str \| None` | Layer name in the layer control. |

#### Layer `shapes`

Hand-written lines and polygons, each with its own text and style. Selected with `"type": "shapes"`.

| Field | Type | Description |
|-------|------|-------------|
| `group` | `str \| None` | Name of a toggleable group. Layers that share a group are switched on and off together in the layer control. |
| `shapes` *(required)* | `list[Shape]` | The geometries to draw. |
| `crs` | `str \| None` | CRS of the WKT coordinates. Defaults to the map's source_crs. |
| `stroke` | `Stroke \| None` | Stroke for every shape without its own. |
| `fill` | `Fill \| None` | Fill for every polygon without its own. |

#### Layer `geojson`

A dataset drawn in one style, with property values on hover. Selected with `"type": "geojson"`.

| Field | Type | Description |
|-------|------|-------------|
| `group` | `str \| None` | Name of a toggleable group. Layers that share a group are switched on and off together in the layer control. |
| `data` | `dict[str, Any] \| None` | Inline GeoJSON: a FeatureCollection, a Feature or a bare geometry. |
| `file` | `FileSource \| None` | Read the features from a file instead of passing them inline. |
| `crs` | `str \| None` | CRS of the inline coordinates. Defaults to the map's source_crs. |
| `hover_fields` | `list[str] \| None` | Property names shown on hover. |
| `stroke` | `Stroke \| None` | Line and border style of every feature. |
| `fill` | `Fill \| None` | Fill of every polygon. |

#### Layer `choropleth`

Polygons colored by the value of one property, with a legend. Selected with `"type": "choropleth"`.

| Field | Type | Description |
|-------|------|-------------|
| `group` | `str \| None` | Name of a toggleable group. Layers that share a group are switched on and off together in the layer control. |
| `data` | `dict[str, Any] \| None` | Inline GeoJSON: a FeatureCollection, a Feature or a bare geometry. |
| `file` | `FileSource \| None` | Read the features from a file instead of passing them inline. |
| `crs` | `str \| None` | CRS of the inline coordinates. Defaults to the map's source_crs. |
| `value_column` *(required)* | `str` | Property that decides the color. Numbers give a color scale, strings give a color per category. |
| `legend_name` | `str \| None` | Legend title. Defaults to value_column. |
| `palette` | `str \| list[str] \| None` | Palette name (see list_map_options) or a list of CSS colors from low to high. Defaults to yellow-red. |
| `categorical` | `bool \| None` | Force categories (true) or a numeric scale (false). Detected when omitted. |
| `vmin` | `float \| None` | Lower end of the numeric color scale. |
| `vmax` | `float \| None` | Upper end of the numeric color scale. |
| `fill_opacity` | `float` | Opacity of the colored areas. |
| `hover_fields` | `list[str] \| None` | Property names shown on hover. |

#### Layer `heatmap`

Point density as a heatmap. Selected with `"type": "heatmap"`.

| Field | Type | Description |
|-------|------|-------------|
| `group` | `str \| None` | Name of a toggleable group. Layers that share a group are switched on and off together in the layer control. |
| `points` | `list[list[float]] \| None` | Inline points as [x, y] or [x, y, intensity]; a point without an intensity counts as 1. Use this or 'file'. |
| `file` | `FileSource \| None` | Read the points from a file. Use this or 'points'. |
| `crs` | `str \| None` | CRS of the inline points. Defaults to the map's source_crs. |
| `intensity_column` | `str \| None` | File only: numeric column that weighs each point. |
| `radius` | `int` | Radius of each point in pixels. |
| `blur` | `int` | Blur in pixels. |
| `min_opacity` | `float` | Opacity where the density is lowest. |
| `name` | `str \| None` | Layer name in the layer control. |

#### Layer `labels`

Text placed on the map without a marker. Selected with `"type": "labels"`.

| Field | Type | Description |
|-------|------|-------------|
| `group` | `str \| None` | Name of a toggleable group. Layers that share a group are switched on and off together in the layer control. |
| `labels` *(required)* | `list[Label]` | The texts to place. |
| `crs` | `str \| None` | CRS of the label positions. Defaults to the map's source_crs. |
| `css` | `dict[str, str] \| None` | CSS overrides, e.g. {'font-size': '14px', 'color': '#c0392b'}. |

#### Shared objects

**`FileSource`**: A data file inside the server's working directory.

| Field | Type | Description |
|-------|------|-------------|
| `path` *(required)* | `str` | File path, relative to the server's working directory. GeoJSON, CSV, GeoPackage, Shapefile, FlatGeobuf, KML, GPX or GML. |
| `x_column` | `str \| None` | CSV only: column with x / longitude. Detected from common names when omitted. |
| `y_column` | `str \| None` | CSV only: column with y / latitude. Detected from common names when omitted. |
| `wkt_column` | `str \| None` | CSV only: column with WKT geometries, used instead of x and y columns. |
| `crs` | `str \| None` | CRS of the coordinates, e.g. 'EPSG:28992'. Overrides the CRS stored in the file. |

**`MarkerPoint`**: One marker.

| Field | Type | Description |
|-------|------|-------------|
| `x` *(required)* | `float` | Longitude, or easting in the source CRS. |
| `y` *(required)* | `float` | Latitude, or northing in the source CRS. |
| `caption` | `str \| None` | Short text shown below the marker. |
| `tooltip` | `str \| None` | Hover text. Markdown is supported. |
| `popup` | `str \| None` | Click text. Markdown is supported. |
| `color` | `str \| None` | CSS color of the marker symbol. |

**`Shape`**: One line, polygon or other geometry.

| Field | Type | Description |
|-------|------|-------------|
| `wkt` *(required)* | `str` | Geometry as WKT, e.g. 'LINESTRING (4.9 52.37, 5.12 52.09)' or 'POLYGON ((...))'. |
| `tooltip` | `str \| None` | Hover text. Markdown is supported. |
| `popup` | `str \| None` | Click text. Markdown is supported. |
| `stroke` | `Stroke \| None` | Overrides the layer's stroke for this shape. |
| `fill` | `Fill \| None` | Overrides the layer's fill for this shape. |

**`Label`**: One text label.

| Field | Type | Description |
|-------|------|-------------|
| `x` *(required)* | `float` | Longitude, or easting in the source CRS. |
| `y` *(required)* | `float` | Latitude, or northing in the source CRS. |
| `text` *(required)* | `str` | The text to show. |

**`Stroke`**: Line and border style.

| Field | Type | Description |
|-------|------|-------------|
| `color` | `str` | CSS color. |
| `weight` | `float` | Width in pixels. |
| `opacity` | `float` | From 0 (invisible) to 1 (solid). |
| `dash_array` | `str \| None` | SVG dash pattern, e.g. '5 10'. |

**`Fill`**: Polygon fill style.

| Field | Type | Description |
|-------|------|-------------|
| `color` | `str` | CSS color. |
| `opacity` | `float` | From 0 (invisible) to 1 (solid). |

**`Legend`**: A legend of named colors. A choropleth draws its own legend; this is for the colors of markers and shapes.

| Field | Type | Description |
|-------|------|-------------|
| `entries` *(required)* | `list[LegendEntry]` | The swatches, top to bottom. |
| `title` | `str \| None` | Heading of the legend. |
| `position` | `Literal['topleft', 'topright', 'bottomleft', 'bottomright']` | Corner of the map. |

**`LegendEntry`**: One swatch of a legend.

| Field | Type | Description |
|-------|------|-------------|
| `color` *(required)* | `str` | CSS color. |
| `label` *(required)* | `str` | What the color stands for. |

**`Center`**: Map center in WGS84.

| Field | Type | Description |
|-------|------|-------------|
| `lat` *(required)* | `float` | Latitude. |
| `lon` *(required)* | `float` | Longitude. |

## Configuration

| Setting | Purpose |
|---------|---------|
| `--root` or `MAPYTA_MCP_ROOT` | The [working directory](#the-working-directory) |
| `MAPYTA_CARTO_API_KEY` | API key for the `cartodb_*` basemaps, which show a watermark without one ([get a free key](https://carto.com/basemaps/apikey)) |

## From Python

The server is a thin layer over two modules that work without it. `mapyta.mcp.spec` holds the specification as Pydantic models and
`mapyta.mcp.builder` turns one into a map, which is useful when a map has to be described as data, in a configuration file for example:

```python
from pathlib import Path

from mapyta.mcp.builder import render_map
from mapyta.mcp.spec import MapSpec

spec = MapSpec.model_validate({"layers": [{"type": "markers", "points": [{"x": 5.1214, "y": 52.0906, "caption": "Dom"}]}]})
result = render_map(spec, root=Path.cwd())
print(result.html_path)
```
