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

```python exec="true" html="true" source="tabbed-right"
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

print(m.to_html())  # markdown-exec: hide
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

```python exec="true"
from typing import get_args

from mapyta.mcp import spec


def describe(name: str, annotation: object) -> str:
    if name == "layers":
        return "list of layers"
    if name == "basemap":
        return "basemap key, or a list of them"
    text = str(annotation).replace("typing.", "").replace("mapyta.mcp.spec.", "").replace("NoneType", "None")
    return text.replace("<class '", "").replace("'>", "").replace("|", "\\|")


def table(model: type) -> str:
    rows = ["| Field | Type | Description |", "|-------|------|-------------|"]
    for name, info in model.model_fields.items():
        if name == "type":
            continue
        required = " *(required)*" if info.is_required() else ""
        rows.append(f"| `{name}`{required} | `{describe(name, info.annotation)}` | {info.description or ''} |")
    return "\n".join(rows)


print("#### The map\n")
print(table(spec.MapSpec))
for layer in get_args(get_args(spec.Layer)[0]):
    kind = get_args(layer.model_fields["type"].annotation)[0]
    print(f"\n#### Layer `{kind}`\n\n{layer.__doc__} Selected with `\"type\": \"{kind}\"`.\n")
    print(table(layer))
print("\n#### Shared objects")
for model in (spec.FileSource, spec.MarkerPoint, spec.Shape, spec.Label, spec.Stroke, spec.Fill, spec.Legend, spec.LegendEntry, spec.Center):
    print(f"\n**`{model.__name__}`**: {model.__doc__}\n")
    print(table(model))
```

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
