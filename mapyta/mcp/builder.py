"""Turn a :class:`~mapyta.mcp.spec.MapSpec` into a map on disk.

Nothing here knows about the Model Context Protocol: :func:`render_map` takes a spec and a working directory and writes the map, which is
what makes the server a thin layer and this module testable without one. All file access is confined to that working directory.
"""

import json
import os
import re
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
from shapely import wkt as shapely_wkt
from shapely.errors import ShapelyError
from shapely.geometry import Point, mapping, shape

from mapyta.config import ClusterStyle, FillStyle, MapConfig, StrokeStyle
from mapyta.coordinates import WGS84, detect_and_transform_coords, transform_geometry
from mapyta.map import Map
from mapyta.mcp.spec import (
    ChoroplethLayer,
    FileSource,
    Fill,
    GeoJsonLayer,
    HeatmapLayer,
    LabelsLayer,
    Layer,
    MapSpec,
    MarkersLayer,
    ShapesLayer,
    Stroke,
)
from mapyta.tiles import CARTO_PROVIDERS

CARTO_API_KEY_ENV = "MAPYTA_CARTO_API_KEY"
"""Environment variable holding the CARTO API key for the ``cartodb_*`` basemaps."""

_TABLE_SUFFIXES = {".csv", ".tsv", ".txt"}
_JSON_SUFFIXES = {".geojson", ".json"}
_HTML_SUFFIXES = {".html", ".htm"}
_X_NAMES = ("x", "lon", "lng", "long", "longitude", "easting")
_Y_NAMES = ("y", "lat", "latitude", "northing")
_WKT_NAMES = ("wkt", "geometry", "geom")
_GEOMETRY_TYPES = {"Point", "MultiPoint", "LineString", "MultiLineString", "Polygon", "MultiPolygon", "GeometryCollection"}
_JOIN_KEY = "_mapyta_id"
_DECIMAL_COMMA = re.compile(r"-?\d+,\d+")


class MapSpecError(ValueError):
    """A map specification that cannot be built, with a message meant for the agent that wrote it."""


@dataclass
class RenderResult:
    """What :func:`render_map` produced.

    Parameters
    ----------
    html_path : Path
        The HTML file that was written.
    layers : list[str]
        One line per layer, describing what was drawn.
    notes : list[str]
        Things the caller should know: skipped features, a PNG that could not be made.
    extent : tuple[float, float, float, float]
        What the map covers, as ``(min_lon, min_lat, max_lon, max_lat)`` in WGS84. A caller that knows where the data should be can
        tell swapped or unprojected coordinates from it.
    png_path : Path | None
        The PNG file, when one was asked for and could be made.
    png_bytes : bytes | None
        The content of that PNG.
    """

    html_path: Path
    layers: list[str]
    extent: tuple[float, float, float, float]
    notes: list[str] = field(default_factory=list)
    png_path: Path | None = None
    png_bytes: bytes | None = None


def resolve_path(root: Path, path: str) -> Path:
    """Resolve *path* against *root* and refuse anything that ends up outside it.

    Parameters
    ----------
    root : Path
        The server's working directory.
    path : str
        A relative path, or an absolute path inside *root*.

    Returns
    -------
    Path
        The absolute, symlink-resolved path.

    Raises
    ------
    MapSpecError
        If the path leaves *root*.
    """
    root = root.resolve()
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root):
        raise MapSpecError(f"'{path}' is outside the working directory {root}. Only files inside it can be read or written.")
    return resolved


def to_wgs84_features(geojson: dict[str, Any], crs: str | None = None) -> list[dict[str, Any]]:
    """Return the features of any GeoJSON object, with their geometries in WGS84.

    Parameters
    ----------
    geojson : dict[str, Any]
        A FeatureCollection, a Feature or a bare geometry.
    crs : str | None
        CRS of the coordinates. ``None`` detects Dutch RD New and reads anything else as WGS84.

    Returns
    -------
    list[dict[str, Any]]
        New Feature dicts; features without a geometry are left out.

    Raises
    ------
    MapSpecError
        If *geojson* is not GeoJSON, a geometry is malformed or *crs* is unknown.
    """
    kind = geojson.get("type")
    if kind == "FeatureCollection":
        raw = geojson.get("features") or []
    elif kind == "Feature":
        raw = [geojson]
    elif kind in _GEOMETRY_TYPES:
        raw = [{"type": "Feature", "properties": {}, "geometry": geojson}]
    else:
        raise MapSpecError(f"Expected GeoJSON (a FeatureCollection, a Feature or a geometry), got an object of type {kind!r}")

    features = []
    for index, feature in enumerate(raw):
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        if not geometry:
            continue
        try:
            transformed = transform_geometry(shape(geometry), crs)
        except Exception as exc:
            raise MapSpecError(f"Feature {index} could not be read (CRS {crs or 'auto-detected'}): {exc}") from exc
        features.append({"type": "Feature", "properties": dict(feature.get("properties") or {}), "geometry": mapping(transformed)})
    return features


def _find_column(columns: list[str], wanted: str | None, candidates: tuple[str, ...]) -> str | None:
    """Return the column to use: the one asked for, or the first whose name is a known alias.

    Parameters
    ----------
    columns : list[str]
        Column names of the table.
    wanted : str | None
        Column named in the spec.
    candidates : tuple[str, ...]
        Lower-case aliases to fall back on.

    Returns
    -------
    str | None
        The column name, or ``None`` when nothing matches.

    Raises
    ------
    MapSpecError
        If *wanted* is not a column of the table.
    """
    if wanted is not None:
        if wanted not in columns:
            raise MapSpecError(f"Column '{wanted}' not found. Available columns: {columns}")
        return wanted
    by_lower = {column.lower(): column for column in columns}
    return next((by_lower[name] for name in candidates if name in by_lower), None)


def _read_table(path: Path) -> list[dict[str, Any]]:
    """Read a delimited text file into plain records.

    The delimiter is sniffed. In a file that is not comma-separated, a column of numbers written with a decimal comma (``155000,5``, as
    Dutch and most other European exports have them) is read as numbers rather than left as text.

    Parameters
    ----------
    path : Path
        The file to read.

    Returns
    -------
    list[dict[str, Any]]
        One dict per row, with missing cells as ``None``.
    """
    table = pd.read_csv(path, sep=None, engine="python")
    with path.open(encoding="utf-8", errors="ignore") as handle:
        header = handle.readline()
    if header.count(",") <= max(header.count(";"), header.count("\t")):
        for name in table.columns:
            values = table[name].dropna()
            if values.empty or not all(isinstance(value, str) and _DECIMAL_COMMA.fullmatch(value) for value in values):
                continue
            table[name] = table[name].str.replace(",", ".", regex=False).astype(float)
    return json.loads(table.to_json(orient="records", date_format="iso") or "[]")


def _table_features(records: list[dict[str, Any]], source: FileSource) -> list[dict[str, Any]]:
    """Build features from table rows, taking the geometry from a WKT column or an x and a y column.

    Parameters
    ----------
    records : list[dict[str, Any]]
        The rows of the table.
    source : FileSource
        Which columns hold the geometry, and in which CRS.

    Returns
    -------
    list[dict[str, Any]]
        Features in WGS84. Rows without a geometry are left out.

    Raises
    ------
    MapSpecError
        If the geometry columns cannot be found, a WKT value cannot be parsed, or no row at all has a geometry.
    """
    columns = list(records[0]) if records else []
    wkt_column = _find_column(columns, source.wkt_column, ())
    x_column = _find_column(columns, source.x_column, _X_NAMES)
    y_column = _find_column(columns, source.y_column, _Y_NAMES)
    if wkt_column is None and (x_column is None or y_column is None):
        wkt_column = _find_column(columns, None, _WKT_NAMES)
    if wkt_column is None and (x_column is None or y_column is None):
        raise MapSpecError(f"No coordinates found in '{source.path}'. Set x_column and y_column, or wkt_column. Available columns: {columns}")

    features = []
    for row_number, record in enumerate(records, start=1):
        if wkt_column is not None:
            value = record.get(wkt_column)
            if value is None:
                continue
            try:
                geometry = shapely_wkt.loads(str(value))
            except ShapelyError as exc:
                raise MapSpecError(f"Row {row_number} of '{source.path}' has no valid WKT in '{wkt_column}': {exc}") from exc
        else:
            x, y = record.get(x_column or ""), record.get(y_column or "")
            if not isinstance(x, int | float) or not isinstance(y, int | float):
                continue
            geometry = Point(x, y)
        features.append({"type": "Feature", "properties": record, "geometry": mapping(geometry)})
    if records and not features:
        used = f"'{wkt_column}'" if wkt_column is not None else f"'{x_column}' and '{y_column}'"
        raise MapSpecError(f"No row of '{source.path}' has a usable geometry in {used}. First row: {records[0]}")
    return to_wgs84_features({"type": "FeatureCollection", "features": features}, source.crs)


def load_features(source: FileSource, root: Path) -> list[dict[str, Any]]:
    """Read a data file into WGS84 features.

    Parameters
    ----------
    source : FileSource
        The file and how to read it.
    root : Path
        The server's working directory.

    Returns
    -------
    list[dict[str, Any]]
        Features in WGS84, each with the row's or feature's attributes as properties.

    Raises
    ------
    MapSpecError
        If the file is missing, outside *root* or cannot be read as geographic data.
    """
    path = resolve_path(root, source.path)
    if not path.is_file():
        raise MapSpecError(f"File '{source.path}' not found in {root.resolve()}")
    suffix = path.suffix.lower()
    try:
        if suffix in _TABLE_SUFFIXES:
            return _table_features(_read_table(path), source)
        if suffix in _JSON_SUFFIXES:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise MapSpecError(f"'{source.path}' is JSON but not GeoJSON")  # noqa: TRY301
            # GeoJSON is WGS84 by specification, but RD New files without a CRS are common enough to detect, and older files name their CRS.
            declared = ((data.get("crs") or {}).get("properties") or {}).get("name")
            return to_wgs84_features(data, source.crs or declared)
        frame = gpd.read_file(path)
        if source.crs is not None:
            frame = frame.set_crs(source.crs, allow_override=True)
        crs = None if frame.crs is None else WGS84
        if frame.crs is not None:
            frame = frame.to_crs(WGS84)
        return to_wgs84_features(json.loads(frame.to_json(default=str)), crs)
    except MapSpecError:
        raise
    except Exception as exc:
        raise MapSpecError(f"Could not read '{source.path}': {exc}") from exc


def inspect_file(path: str, root: Path) -> dict[str, Any]:
    """Describe a data file, so a map specification can name its columns.

    Parameters
    ----------
    path : str
        File path, relative to *root*.
    root : Path
        The server's working directory.

    Returns
    -------
    dict[str, Any]
        Feature count, geometry types, the bounds in WGS84, and each column with an example value.

    Raises
    ------
    MapSpecError
        If the file is missing, outside *root* or unreadable. A table without recognisable coordinates is described rather than refused.
    """
    resolved = resolve_path(root, path)
    if not resolved.is_file():
        raise MapSpecError(f"File '{path}' not found in {root.resolve()}")
    if resolved.suffix.lower() in _TABLE_SUFFIXES:
        try:
            records = _read_table(resolved)
        except Exception as exc:
            raise MapSpecError(f"Could not read '{path}': {exc}") from exc
        try:
            features = _table_features(records, FileSource(path=path))
        except MapSpecError as exc:
            return {"path": path, "rows": len(records), "columns": _examples(records), "geometry": str(exc)}
        rows = len(records)
    else:
        features = load_features(FileSource(path=path), root)
        rows = None

    bounds = None
    if features:
        boxes = [shape(feature["geometry"]).bounds for feature in features]
        bounds = {
            "min_lon": min(box[0] for box in boxes),
            "min_lat": min(box[1] for box in boxes),
            "max_lon": max(box[2] for box in boxes),
            "max_lat": max(box[3] for box in boxes),
        }
    description: dict[str, Any] = {"path": path}
    if rows is not None and rows != len(features):
        description["rows"] = rows
        description["note"] = f"{rows - len(features)} rows have no coordinates and will not be drawn"
    return {
        **description,
        "features": len(features),
        "geometry_types": sorted({feature["geometry"]["type"] for feature in features}),
        "bounds_wgs84": bounds,
        "columns": _examples([feature["properties"] for feature in features]),
    }


def _examples(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Return each column of *records* with its first non-empty value."""
    examples: dict[str, Any] = {}
    for record in records:
        for name, value in record.items():
            if examples.get(name) is None:
                examples[name] = value
    return examples


def _stroke(stroke: Stroke | None) -> StrokeStyle | None:
    return None if stroke is None else StrokeStyle(**stroke.model_dump())


def _fill(fill: Fill | None) -> FillStyle | None:
    return None if fill is None else FillStyle(**fill.model_dump())


def _text(value: Any) -> str | None:  # noqa: ANN401
    return None if value is None else str(value)


def _column(features: list[dict[str, Any]], column: str | None, layer_type: str) -> list[str | None] | None:
    """Return the values of *column* across *features* as text, or ``None`` when no column is asked for.

    Raises
    ------
    MapSpecError
        If no feature has the column.
    """
    if column is None:
        return None
    _require_properties(features, [column], layer_type)
    return [_text(feature["properties"].get(column)) for feature in features]


def _require_properties(features: list[dict[str, Any]], names: list[str], layer_type: str) -> None:
    """Check that every name in *names* is a property of the data.

    Raises
    ------
    MapSpecError
        If a name is missing; the message lists the properties that do exist.
    """
    available = sorted({name for feature in features for name in feature["properties"]})
    missing = [name for name in names if name not in available]
    if missing:
        raise MapSpecError(f"The {layer_type} layer refers to {missing}, which the data does not have. Available: {available}")


def _points_only(features: list[dict[str, Any]], layer_type: str, notes: list[str]) -> list[dict[str, Any]]:
    """Keep the Point features, noting how many others were dropped.

    Raises
    ------
    MapSpecError
        If no Point feature is left.
    """
    points = [feature for feature in features if feature["geometry"]["type"] == "Point"]
    if not points:
        raise MapSpecError(f"The {layer_type} layer has no point features to draw")
    if len(points) < len(features):
        notes.append(f"{layer_type}: skipped {len(features) - len(points)} features that are not points")
    return points


def _add_markers(m: Map, layer: MarkersLayer, spec: MapSpec, root: Path, notes: list[str]) -> str:
    if layer.points is not None:
        if not layer.points:
            raise MapSpecError("The markers layer has an empty 'points' list")
        collection = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": point.model_dump(exclude={"x", "y"}),
                    "geometry": {"type": "Point", "coordinates": [point.x, point.y]},
                }
                for point in layer.points
            ],
        }
        features = to_wgs84_features(collection, layer.crs or spec.source_crs)
        columns = {name: name for name in ("caption", "tooltip", "popup", "color")}
        columns = {name: column if any(f["properties"][column] is not None for f in features) else None for name, column in columns.items()}
    else:
        assert layer.file is not None  # guaranteed by the spec validator
        features = _points_only(load_features(layer.file, root), "markers", notes)
        columns = {"caption": layer.caption_column, "tooltip": layer.tooltip_column, "popup": layer.popup_column, "color": layer.color_column}

    colors = _column(features, columns["color"], "markers")
    m.add_points(
        [Point(feature["geometry"]["coordinates"][:2]) for feature in features],
        marker=layer.marker,
        captions=_column(features, columns["caption"], "markers"),
        # A point without a colour falls back to the layer's default, which add_points spells as an empty string.
        colors=None if colors is None else [color or "" for color in colors],
        tooltips=_column(features, columns["tooltip"], "markers"),
        popups=_column(features, columns["popup"], "markers"),
        name=layer.name,
        cluster=ClusterStyle() if layer.cluster else None,
    )
    return f"markers: {len(features)} points" + (" (clustered)" if layer.cluster else "")


def _add_shapes(m: Map, layer: ShapesLayer, spec: MapSpec) -> str:
    crs = layer.crs or spec.source_crs
    for index, item in enumerate(layer.shapes):
        try:
            geometry = transform_geometry(shapely_wkt.loads(item.wkt), crs)
        except Exception as exc:
            raise MapSpecError(f"Shape {index} has no valid WKT (CRS {crs or 'auto-detected'}): {exc}") from exc
        m.add_geometry(
            geometry,
            tooltip=item.tooltip,
            popup=item.popup,
            stroke=_stroke(item.stroke or layer.stroke),
            fill=_fill(item.fill or layer.fill),
        )
    return f"shapes: {len(layer.shapes)} geometries"


def _data_features(layer: GeoJsonLayer | ChoroplethLayer, spec: MapSpec, root: Path) -> list[dict[str, Any]]:
    """Return the features of a layer that takes inline GeoJSON or a file.

    Raises
    ------
    MapSpecError
        If the layer has no features, or names a hover field the data does not have.
    """
    if layer.file is not None:
        features = load_features(layer.file, root)
    else:
        assert layer.data is not None  # guaranteed by the spec validator
        features = to_wgs84_features(layer.data, layer.crs or spec.source_crs)
    if not features:
        raise MapSpecError(f"The {layer.type} layer has no features to draw")
    if layer.hover_fields:
        _require_properties(features, layer.hover_fields, layer.type)
        # Folium refuses a hover field that even one feature lacks, so every feature gets all of them.
        for feature in features:
            for name in layer.hover_fields:
                feature["properties"].setdefault(name, None)
    return features


def _add_geojson(m: Map, layer: GeoJsonLayer, spec: MapSpec, root: Path) -> str:
    features = _data_features(layer, spec, root)
    style: dict[str, Any] = {}
    if layer.stroke is not None:
        style.update(color=layer.stroke.color, weight=layer.stroke.weight, opacity=layer.stroke.opacity)
        if layer.stroke.dash_array is not None:
            style["dashArray"] = layer.stroke.dash_array
    if layer.fill is not None:
        style.update(fillColor=layer.fill.color, fillOpacity=layer.fill.opacity)
    m.add_geojson({"type": "FeatureCollection", "features": features}, hover_fields=layer.hover_fields, style=style or None)
    return f"geojson: {len(features)} features"


def _add_choropleth(m: Map, layer: ChoroplethLayer, spec: MapSpec, root: Path) -> str:
    features = _data_features(layer, spec, root)
    _require_properties(features, [layer.value_column], "choropleth")
    # Joining on a key of our own spares the agent from having to find a unique property.
    for index, feature in enumerate(features):
        feature["properties"][_JOIN_KEY] = str(index)
    m.add_choropleth(
        {"type": "FeatureCollection", "features": features},
        value_column=layer.value_column,
        key_on=f"feature.properties.{_JOIN_KEY}",
        vmin=layer.vmin,
        vmax=layer.vmax,
        legend_name=layer.legend_name,
        fill_opacity=layer.fill_opacity,
        hover_fields=layer.hover_fields,
        colors=layer.palette,
        categorical=layer.categorical,
    )
    return f"choropleth: {len(features)} features colored by '{layer.value_column}'"


def _add_heatmap(m: Map, layer: HeatmapLayer, spec: MapSpec, root: Path, notes: list[str]) -> str:
    if layer.points is not None:
        if not layer.points:
            raise MapSpecError("The heatmap layer has an empty 'points' list")
        try:
            coords = detect_and_transform_coords([(point[0], point[1]) for point in layer.points], layer.crs or spec.source_crs)
        except Exception as exc:
            raise MapSpecError(f"The heatmap points could not be transformed: {exc}") from exc
        weights: list[Any] = [point[2] if len(point) == 3 else None for point in layer.points]
    else:
        assert layer.file is not None  # guaranteed by the spec validator
        features = _points_only(load_features(layer.file, root), "heatmap", notes)
        coords = [tuple(feature["geometry"]["coordinates"][:2]) for feature in features]
        weights = [None] * len(features)
        if layer.intensity_column is not None:
            _require_properties(features, [layer.intensity_column], "heatmap")
            weights = [feature["properties"].get(layer.intensity_column) for feature in features]

    # Folium needs every point in the same form, so once one point has a weight the others count as 1.
    weighted = any(isinstance(weight, int | float) for weight in weights)
    points: list[tuple[float, ...]] = []
    for (lon, lat), weight in zip(coords, weights, strict=True):
        points.append((lat, lon, float(weight) if isinstance(weight, int | float) else 1.0) if weighted else (lat, lon))
    m.add_heatmap(points, style={"radius": layer.radius, "blur": layer.blur, "min_opacity": layer.min_opacity}, name=layer.name)  # ty: ignore[invalid-argument-type]
    return f"heatmap: {len(points)} points"


def _add_labels(m: Map, layer: LabelsLayer, spec: MapSpec) -> str:
    try:
        coords = detect_and_transform_coords([(label.x, label.y) for label in layer.labels], layer.crs or spec.source_crs)
    except Exception as exc:
        raise MapSpecError(f"The label positions could not be transformed: {exc}") from exc
    for label, (lon, lat) in zip(layer.labels, coords, strict=True):
        m.add_text(Point(lon, lat), label.text, style=layer.css)
    return f"labels: {len(layer.labels)} texts"


def _add_layer(m: Map, layer: Layer, spec: MapSpec, root: Path, notes: list[str]) -> str:
    """Draw one layer on the map and return the line that describes it."""
    if isinstance(layer, MarkersLayer):
        return _add_markers(m, layer, spec, root, notes)
    if isinstance(layer, ShapesLayer):
        return _add_shapes(m, layer, spec)
    if isinstance(layer, GeoJsonLayer):
        return _add_geojson(m, layer, spec, root)
    if isinstance(layer, ChoroplethLayer):
        return _add_choropleth(m, layer, spec, root)
    if isinstance(layer, HeatmapLayer):
        return _add_heatmap(m, layer, spec, root, notes)
    return _add_labels(m, layer, spec)


def build_map(spec: MapSpec, root: Path) -> tuple[Map, list[str], list[str]]:
    """Build the map a specification describes, without writing anything.

    Parameters
    ----------
    spec : MapSpec
        The map to build.
    root : Path
        The server's working directory, which the data files of the spec are read from.

    Returns
    -------
    tuple[Map, list[str], list[str]]
        The map, one line per layer describing what was drawn, and notes for the caller.

    Raises
    ------
    MapSpecError
        If the specification cannot be built.
    """
    notes: list[str] = []
    basemaps = spec.basemap if isinstance(spec.basemap, list) else [spec.basemap]
    carto_api_key = os.environ.get(CARTO_API_KEY_ENV)
    if not carto_api_key and any(key in CARTO_PROVIDERS for key in basemaps):
        notes.append(f"The cartodb_* basemaps show an 'API key required' watermark until {CARTO_API_KEY_ENV} is set for the server.")
    if spec.zoom is not None and spec.center is None:
        notes.append("'zoom' was ignored: without a 'center' the map fits its data.")

    config = MapConfig(
        tile_layer=list(basemaps),
        fullscreen=spec.fullscreen,
        minimap=spec.minimap,
        measure_control=spec.measure_control,
        home_button=spec.home_button,
        carto_api_key=carto_api_key,
    )
    if spec.zoom is not None:
        config.zoom_start = spec.zoom
    with warnings.catch_warnings():
        # The missing CARTO key is reported as a note; a warning on stderr would never reach the agent.
        warnings.simplefilter("ignore", UserWarning)
        m = Map(center=(spec.center.lat, spec.center.lon) if spec.center else None, title=spec.title, config=config)

    summary: list[str] = []
    groups: set[str] = set()
    for layer in spec.layers:
        if layer.group is None:
            m.reset_target()
        elif layer.group in groups:
            m.set_feature_group(layer.group)
        else:
            m.create_feature_group(layer.group)
            groups.add(layer.group)
        summary.append(_add_layer(m, layer, spec, root, notes) + (f" [group: {layer.group}]" if layer.group else ""))
    m.reset_target()

    if spec.legend is not None:
        m.add_legend([(entry.color, entry.label) for entry in spec.legend.entries], title=spec.legend.title, position=spec.legend.position)

    named = any(getattr(layer, "name", None) for layer in spec.layers)
    wants_control = bool(groups) or len(basemaps) > 1 or named
    if spec.layer_control if spec.layer_control is not None else wants_control:
        m.add_layer_control()
    return m, summary, notes


def _output_path(spec: MapSpec, root: Path) -> Path:
    """Return where the HTML goes, refusing to replace a file that is not a map.

    Raises
    ------
    MapSpecError
        If the output is outside *root*, is not an HTML file, or would overwrite something other than a map.
    """
    path = resolve_path(root, spec.output)
    if not path.suffix:
        path = path.with_suffix(".html")
    if path.suffix.lower() not in _HTML_SUFFIXES:
        raise MapSpecError(f"'output' must be an .html file, got '{spec.output}'")
    if path.exists() and (not path.is_file() or "leaflet" not in path.read_text(encoding="utf-8", errors="ignore").lower()):
        raise MapSpecError(f"'{spec.output}' exists and is not a map, so it is not overwritten. Choose another 'output'.")
    return path


def _extent(m: Map) -> tuple[float, float, float, float]:
    """Return the bounding box of everything on the map as ``(min_lon, min_lat, max_lon, max_lat)``.

    Every layer type leaves at least one feature on the map, and a specification has at least one layer, so there is always a box.
    """
    boxes = [shape(feature["geometry"]).bounds for feature in m.to_geojson()["features"]]
    return (min(box[0] for box in boxes), min(box[1] for box in boxes), max(box[2] for box in boxes), max(box[3] for box in boxes))


def render_map(spec: MapSpec, root: Path) -> RenderResult:
    """Build the map a specification describes and write it to disk.

    Parameters
    ----------
    spec : MapSpec
        The map to build.
    root : Path
        The server's working directory. Data files are read from it and the map is written into it.

    Returns
    -------
    RenderResult
        Where the map was written and what it holds.

    Raises
    ------
    MapSpecError
        If the specification cannot be built or its output cannot be written.
    """
    html_path = _output_path(spec, root)
    m, summary, notes = build_map(spec, root)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    m.to_html(html_path)
    result = RenderResult(html_path=html_path, layers=summary, notes=notes, extent=_extent(m))

    if spec.png:
        png_path = html_path.with_suffix(".png")
        try:
            m.to_image(png_path)
            result.png_bytes = png_path.read_bytes()
            result.png_path = png_path
        except Exception as exc:  # a missing browser must not cost the caller the HTML that was already written
            first_line = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
            notes.append(f"No PNG was made: {first_line} The HTML map is complete.")
    return result
