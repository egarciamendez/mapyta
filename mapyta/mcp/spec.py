"""Declarative map specification: the input of the ``create_map`` MCP tool.

Every model is a plain description of what should be on the map. :mod:`mapyta.mcp.builder` turns a :class:`MapSpec` into a
:class:`~mapyta.map.Map`. Coordinates are always ``x`` (longitude or easting) before ``y`` (latitude or northing), as in Shapely and GeoJSON.
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mapyta.tiles import TileProviderKey

LegendPosition = Literal["topleft", "topright", "bottomleft", "bottomright"]


class _Model(BaseModel):
    """Base model that rejects unknown fields, so a misspelled option is reported instead of ignored."""

    model_config = ConfigDict(extra="forbid")


class FileSource(_Model):
    """A data file inside the server's working directory."""

    path: str = Field(
        description="File path, relative to the server's working directory. GeoJSON, CSV, GeoPackage, Shapefile, FlatGeobuf, KML, GPX or GML."
    )
    x_column: str | None = Field(default=None, description="CSV only: column with x / longitude. Detected from common names when omitted.")
    y_column: str | None = Field(default=None, description="CSV only: column with y / latitude. Detected from common names when omitted.")
    wkt_column: str | None = Field(default=None, description="CSV only: column with WKT geometries, used instead of x and y columns.")
    crs: str | None = Field(default=None, description="CRS of the coordinates, e.g. 'EPSG:28992'. Overrides the CRS stored in the file.")


class Stroke(_Model):
    """Line and border style."""

    color: str = Field(default="#3388ff", description="CSS color.")
    weight: float = Field(default=3.0, description="Width in pixels.")
    opacity: float = Field(default=1.0, ge=0, le=1, description="From 0 (invisible) to 1 (solid).")
    dash_array: str | None = Field(default=None, description="SVG dash pattern, e.g. '5 10'.")


class Fill(_Model):
    """Polygon fill style."""

    color: str = Field(default="#3388ff", description="CSS color.")
    opacity: float = Field(default=0.2, ge=0, le=1, description="From 0 (invisible) to 1 (solid).")


class _Layer(_Model):
    group: str | None = Field(
        default=None,
        description="Name of a toggleable group. Layers that share a group are switched on and off together in the layer control.",
    )


class _DataLayer(_Layer):
    data: dict[str, Any] | None = Field(default=None, description="Inline GeoJSON: a FeatureCollection, a Feature or a bare geometry.")
    file: FileSource | None = Field(default=None, description="Read the features from a file instead of passing them inline.")
    crs: str | None = Field(default=None, description="CRS of the inline coordinates. Defaults to the map's source_crs.")


class MarkerPoint(_Model):
    """One marker."""

    x: float = Field(description="Longitude, or easting in the source CRS.")
    y: float = Field(description="Latitude, or northing in the source CRS.")
    caption: str | None = Field(default=None, description="Short text shown below the marker.")
    tooltip: str | None = Field(default=None, description="Hover text. Markdown is supported.")
    popup: str | None = Field(default=None, description="Click text. Markdown is supported.")
    color: str | None = Field(default=None, description="CSS color of the marker symbol.")


class MarkersLayer(_Layer):
    """Markers, given inline or read from a file with point geometries."""

    type: Literal["markers"]
    points: list[MarkerPoint] | None = Field(default=None, description="Inline markers. Use this or 'file'.")
    file: FileSource | None = Field(default=None, description="Read the markers from a file. Use this or 'points'.")
    crs: str | None = Field(default=None, description="CRS of the inline points. Defaults to the map's source_crs.")
    caption_column: str | None = Field(default=None, description="File only: column shown below each marker.")
    tooltip_column: str | None = Field(default=None, description="File only: column shown on hover.")
    popup_column: str | None = Field(default=None, description="File only: column shown on click.")
    color_column: str | None = Field(default=None, description="File only: column with a CSS color per marker.")
    color_by: str | None = Field(
        default=None,
        description="File only: column with a category per marker, e.g. a status. Each value gets its own color and the map gets a legend.",
    )
    color_map: dict[str, str] | None = Field(
        default=None,
        description="With color_by: the CSS color of a value, e.g. {'gereed': '#27ae60'}. Values left out get a color from a default palette.",
    )
    marker: str | None = Field(
        default=None,
        description="Symbol for every marker: an emoji ('📍'), a Font Awesome name ('fa-house') or a Glyphicon name ('home').",
    )
    cluster: bool = Field(default=False, description="Group nearby markers into bubbles. Turn on above a few thousand markers.")
    name: str | None = Field(default=None, description="Layer name in the layer control.")

    @model_validator(mode="after")
    def _one_source(self) -> "MarkersLayer":
        _require_one_source(self.type, points=self.points, file=self.file)
        if self.color_by is not None and self.file is None:
            raise ValueError("'color_by' colors the markers of a file; give inline points their own 'color'")
        if self.color_by is not None and self.color_column is not None:
            raise ValueError("Use 'color_by' or 'color_column', not both")
        if self.color_map is not None and self.color_by is None:
            raise ValueError("'color_map' needs 'color_by'")
        return self


class Shape(_Model):
    """One line, polygon or other geometry."""

    wkt: str = Field(description="Geometry as WKT, e.g. 'LINESTRING (4.9 52.37, 5.12 52.09)' or 'POLYGON ((...))'.")
    tooltip: str | None = Field(default=None, description="Hover text. Markdown is supported.")
    popup: str | None = Field(default=None, description="Click text. Markdown is supported.")
    stroke: Stroke | None = Field(default=None, description="Overrides the layer's stroke for this shape.")
    fill: Fill | None = Field(default=None, description="Overrides the layer's fill for this shape.")


class ShapesLayer(_Layer):
    """Hand-written lines and polygons, each with its own text and style."""

    type: Literal["shapes"]
    shapes: list[Shape] = Field(min_length=1, description="The geometries to draw.")
    crs: str | None = Field(default=None, description="CRS of the WKT coordinates. Defaults to the map's source_crs.")
    stroke: Stroke | None = Field(default=None, description="Stroke for every shape without its own.")
    fill: Fill | None = Field(default=None, description="Fill for every polygon without its own.")


class GeoJsonLayer(_DataLayer):
    """A dataset drawn in one style, with property values on hover."""

    type: Literal["geojson"]
    hover_fields: list[str] | None = Field(default=None, description="Property names shown on hover.")
    stroke: Stroke | None = Field(default=None, description="Line and border style of every feature.")
    fill: Fill | None = Field(default=None, description="Fill of every polygon.")

    @model_validator(mode="after")
    def _one_source(self) -> "GeoJsonLayer":
        _require_one_source(self.type, data=self.data, file=self.file)
        return self


class ChoroplethLayer(_DataLayer):
    """Polygons colored by the value of one property, with a legend."""

    type: Literal["choropleth"]
    value_column: str = Field(description="Property that decides the color. Numbers give a color scale, strings give a color per category.")
    legend_name: str | None = Field(default=None, description="Legend title. Defaults to value_column.")
    palette: str | list[str] | None = Field(
        default=None,
        description="Palette name (see list_map_options) or a list of CSS colors from low to high. Defaults to yellow-red.",
    )
    categorical: bool | None = Field(default=None, description="Force categories (true) or a numeric scale (false). Detected when omitted.")
    vmin: float | None = Field(default=None, description="Lower end of the numeric color scale.")
    vmax: float | None = Field(default=None, description="Upper end of the numeric color scale.")
    fill_opacity: float = Field(default=0.7, ge=0, le=1, description="Opacity of the colored areas.")
    hover_fields: list[str] | None = Field(default=None, description="Property names shown on hover.")

    @model_validator(mode="after")
    def _one_source(self) -> "ChoroplethLayer":
        _require_one_source(self.type, data=self.data, file=self.file)
        return self


class HeatmapLayer(_Layer):
    """Point density as a heatmap."""

    type: Literal["heatmap"]
    points: list[list[float]] | None = Field(
        default=None, description="Inline points as [x, y] or [x, y, intensity]; a point without an intensity counts as 1. Use this or 'file'."
    )
    file: FileSource | None = Field(default=None, description="Read the points from a file. Use this or 'points'.")
    crs: str | None = Field(default=None, description="CRS of the inline points. Defaults to the map's source_crs.")
    intensity_column: str | None = Field(default=None, description="File only: numeric column that weighs each point.")
    radius: int = Field(default=15, gt=0, description="Radius of each point in pixels.")
    blur: int = Field(default=10, ge=0, description="Blur in pixels.")
    min_opacity: float = Field(default=0.3, ge=0, le=1, description="Opacity where the density is lowest.")
    name: str | None = Field(default=None, description="Layer name in the layer control.")

    @model_validator(mode="after")
    def _one_source(self) -> "HeatmapLayer":
        _require_one_source(self.type, points=self.points, file=self.file)
        for point in self.points or []:
            if len(point) not in (2, 3):
                raise ValueError(f"A heatmap point is [x, y] or [x, y, intensity], got {point}")
        return self


class Label(_Model):
    """One text label."""

    x: float = Field(description="Longitude, or easting in the source CRS.")
    y: float = Field(description="Latitude, or northing in the source CRS.")
    text: str = Field(description="The text to show.")


class LabelsLayer(_Layer):
    """Text placed on the map without a marker."""

    type: Literal["labels"]
    labels: list[Label] = Field(min_length=1, description="The texts to place.")
    crs: str | None = Field(default=None, description="CRS of the label positions. Defaults to the map's source_crs.")
    css: dict[str, str] | None = Field(default=None, description="CSS overrides, e.g. {'font-size': '14px', 'color': '#c0392b'}.")


Layer = Annotated[
    MarkersLayer | ShapesLayer | GeoJsonLayer | ChoroplethLayer | HeatmapLayer | LabelsLayer,
    Field(discriminator="type"),
]


class LegendEntry(_Model):
    """One swatch of a legend."""

    color: str = Field(description="CSS color.")
    label: str = Field(description="What the color stands for.")


class Legend(_Model):
    """A legend of named colors. A choropleth draws its own legend; this is for the colors of markers and shapes."""

    entries: list[LegendEntry] = Field(min_length=1, description="The swatches, top to bottom.")
    title: str | None = Field(default=None, description="Heading of the legend.")
    position: LegendPosition = Field(default="bottomright", description="Corner of the map.")


class Center(_Model):
    """Map center in WGS84."""

    lat: float = Field(ge=-90, le=90, description="Latitude.")
    lon: float = Field(ge=-180, le=180, description="Longitude.")


class MapSpec(_Model):
    """A complete map: its layers, its frame and where it is written."""

    layers: list[Layer] = Field(min_length=1, description="What to draw, bottom layer first.")
    title: str | None = Field(default=None, description="Title shown at the top of the map.")
    output: str = Field(default="map.html", description="HTML file to write, relative to the server's working directory.")
    png: bool = Field(default=False, description="Also render a PNG and return it as an image. Needs the 'export' extra and Chrome.")
    basemap: TileProviderKey | Annotated[list[TileProviderKey], Field(min_length=1)] = Field(
        default="openstreetmap",
        description="Background map. A list gives the reader a choice. See list_map_options.",
    )
    source_crs: str | None = Field(
        default=None,
        description="CRS of all inline coordinates, e.g. 'EPSG:28992'. When omitted, Dutch RD New is detected and anything else is read as WGS84.",
    )
    center: Center | None = Field(default=None, description="Map center. The map fits its data when omitted.")
    zoom: int | None = Field(
        default=None, ge=0, le=19, description="Initial zoom level, from 0 (the world) to 19 (a building). Only used together with center."
    )
    legend: Legend | None = Field(default=None, description="A legend of named colors, for the colors of markers and shapes.")
    layer_control: bool | None = Field(default=None, description="Show the layer toggle. On by default when the map has groups or several basemaps.")
    fullscreen: bool = Field(default=False, description="Add a fullscreen button.")
    minimap: bool = Field(default=False, description="Add an overview inset.")
    measure_control: bool = Field(default=False, description="Add a distance and area measuring tool.")
    home_button: bool = Field(default=False, description="Add a button that returns to the opening view.")


def _require_one_source(layer_type: str, **sources: object) -> None:
    """Check that exactly one of *sources* is given.

    Parameters
    ----------
    layer_type : str
        Layer type, for the error message.
    **sources : object
        The mutually exclusive fields by name.

    Raises
    ------
    ValueError
        If none or more than one of the fields is set.
    """
    given = [name for name, value in sources.items() if value is not None]
    if len(given) != 1:
        names = " or ".join(f"'{name}'" for name in sources)
        raise ValueError(f"A {layer_type} layer needs exactly one of {names}")
