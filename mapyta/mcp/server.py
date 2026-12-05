"""The Mapyta MCP server: three tools around one declarative map specification."""

import argparse
import inspect
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from mapyta.export import check_selenium
from mapyta.mcp.builder import CARTO_API_KEY_ENV, MapSpecError, RenderResult, inspect_file, render_map
from mapyta.mcp.spec import MapSpec
from mapyta.style import PALETTES
from mapyta.tiles import CARTO_PROVIDERS, TILE_PROVIDERS

ROOT_ENV = "MAPYTA_MCP_ROOT"
"""Environment variable naming the working directory, used when ``--root`` is not given."""

INSTRUCTIONS = """\
Build interactive maps (Leaflet, standalone HTML) with Mapyta.

Call create_map with every layer of the map at once; each call writes a complete map, so to change a map, send all of it again.
The reply states the extent of the map: check it against where the data should be.
Coordinates are x before y: longitude then latitude, or easting then northing. Dutch RD New (EPSG:28992) is detected automatically; name any other
CRS in source_crs. Pass small data inline and larger data as a file path; call inspect_data_file first to learn a file's columns.
Files are read from, and maps written to, the server's working directory only. Tooltips and popups accept Markdown.
"""


def _png_support() -> str:
    """Say whether this server can render PNG images, and why not when it cannot."""
    try:
        check_selenium()
    except (ImportError, RuntimeError) as exc:
        return f"unavailable: {str(exc).splitlines()[0]}"
    return "available"


def _signature_of(model: type[BaseModel]) -> inspect.Signature:
    """Return a function signature with one keyword argument per field of *model*, keeping each field's description and default.

    Parameters
    ----------
    model : type[BaseModel]
        The model whose fields become the arguments.

    Returns
    -------
    inspect.Signature
        The signature, from which the MCP SDK derives the tool's input schema.
    """
    parameters = [
        inspect.Parameter(
            name,
            inspect.Parameter.KEYWORD_ONLY,
            annotation=Annotated[info.annotation, info],
            default=inspect.Parameter.empty if info.is_required() else info.default,
        )
        for name, info in model.model_fields.items()
    ]
    return inspect.Signature(parameters, return_annotation=list[Any])


def _reply(result: RenderResult) -> list[Any]:
    """Describe a rendered map to the agent: where it is, what it holds and covers, and the PNG when there is one."""
    lines = [f"Map written to {result.html_path}", "Open it in a browser to pan, zoom and hover.", "", "Layers:"]
    lines += [f"- {line}" for line in result.layers]
    west, south, east, north = result.extent
    lines += ["", f"Extent (WGS84): longitude {west:.4f} to {east:.4f}, latitude {south:.4f} to {north:.4f}"]
    lines.append("If that is not where the data should be, x and y are swapped or source_crs is wrong.")
    if result.png_path is not None:
        lines += ["", f"PNG written to {result.png_path}"]
    if result.notes:
        lines += ["", "Notes:", *(f"- {note}" for note in result.notes)]
    content: list[Any] = ["\n".join(lines)]
    if result.png_bytes is not None:
        content.append(Image(data=result.png_bytes, format="png"))
    return content


def create_server(root: Path) -> MCPServer:
    """Create the MCP server.

    Parameters
    ----------
    root : Path
        Working directory: the only place data files are read from and maps are written to.

    Returns
    -------
    MCPServer
        The server, with its tools registered and not yet running.
    """
    root = root.resolve()
    server = MCPServer("mapyta", instructions=INSTRUCTIONS, website_url="https://egarciamendez.github.io/mapyta")

    def create_map(**arguments: Any) -> list[Any]:  # noqa: ANN401
        """Build an interactive map and write it as a standalone HTML file.

        Layer types: 'markers' (points with captions, tooltips and colors; 'color_by' colors the markers of a file by a category column),
        'shapes' (lines and polygons as WKT), 'geojson' (a dataset in one style), 'choropleth' (polygons colored by a value), 'heatmap'
        (point density) and 'labels' (text). Returns the path of the HTML file, a summary per layer, the extent of the map, and the map
        as a PNG image when 'png' is true.
        """
        try:
            result = render_map(MapSpec.model_validate(arguments), root)
        except MapSpecError as exc:
            raise ToolError(str(exc)) from exc
        except Exception as exc:
            raise ToolError(f"The map could not be built: {type(exc).__name__}: {exc}") from exc

        return _reply(result)

    # The tool takes the fields of MapSpec as its own arguments, so an agent passes 'layers' and 'title' directly instead of wrapping
    # them in one object. Unstructured, because the reply mixes text with an image.
    create_map.__signature__ = _signature_of(MapSpec)  # ty: ignore[unresolved-attribute]
    server.tool(
        title="Create map",
        structured_output=False,
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=False),
    )(create_map)

    @server.tool(title="Inspect data file", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def inspect_data_file(
        path: Annotated[str, Field(description="File path, relative to the server's working directory.")],
    ) -> dict[str, Any]:
        """Describe a GeoJSON, CSV, GeoPackage or Shapefile: feature count, geometry types, bounds, and every column with an example value.

        Call this before create_map to learn which columns a file has.
        """
        try:
            return inspect_file(path, root)
        except MapSpecError as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(title="List map options", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def list_map_options() -> dict[str, Any]:
        """List the basemaps and color palettes create_map accepts, the working directory, and whether PNG output is available."""
        needs_key = f" (needs {CARTO_API_KEY_ENV})"
        return {
            "working_directory": str(root),
            "basemaps": {key: provider["name"] + (needs_key if key in CARTO_PROVIDERS else "") for key, provider in TILE_PROVIDERS.items()},
            "palettes": PALETTES,
            "png": _png_support(),
            "markers": "An emoji ('📍'), a Font Awesome 6 name ('fa-house', 'fa-solid fa-tree') or a Glyphicon name ('home', 'triangle-bottom').",
        }

    return server


def run(argv: Sequence[str] | None = None) -> None:
    """Parse the command line and serve over stdio until the client disconnects.

    Parameters
    ----------
    argv : Sequence[str] | None
        Command-line arguments. ``None`` reads them from ``sys.argv``.
    """
    parser = argparse.ArgumentParser(prog="mapyta-mcp", description="MCP server that lets an AI agent build Mapyta maps.")
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help=f"Working directory: data files are read from it and maps are written into it. Defaults to ${ROOT_ENV}, then the current directory.",
    )
    args = parser.parse_args(argv)
    root = args.root or Path(os.environ.get(ROOT_ENV) or Path.cwd())
    if not root.is_dir():
        parser.error(f"working directory {root} does not exist")
    create_server(root).run("stdio")
