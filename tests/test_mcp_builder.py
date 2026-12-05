"""BDD-style tests for building a map from a declarative specification."""

import json
import re
import struct
import zlib
from pathlib import Path
from typing import Any
from unittest.mock import patch

import geopandas as gpd
import pytest
from pydantic import ValidationError
from shapely.geometry import Point

from mapyta import Map
from mapyta.mcp.builder import (
    CARTO_API_KEY_ENV,
    MapSpecError,
    build_map,
    inspect_file,
    load_features,
    render_map,
    resolve_path,
    to_wgs84_features,
)
from mapyta.mcp.spec import FileSource, MapSpec

SQUARE = {"type": "Polygon", "coordinates": [[[4.8, 52.3], [4.9, 52.3], [4.9, 52.4], [4.8, 52.4], [4.8, 52.3]]]}
ZONES = {
    "type": "FeatureCollection",
    "features": [
        {"type": "Feature", "properties": {"name": "A", "score": 1.0, "use": "park"}, "geometry": SQUARE},
        {"type": "Feature", "properties": {"name": "B", "score": 5.0}, "geometry": SQUARE},
    ],
}


_IHDR = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
_IDAT = zlib.compress(b"\x00\x00")


def _png(pixels: bytes | None = None) -> bytes:
    """A PNG file of one pixel, as the browser export would return it."""
    chunks = [(b"IHDR", _IHDR), (b"IDAT", _IDAT if pixels is None else zlib.compress(pixels)), (b"IEND", b"")]
    return b"\x89PNG\r\n\x1a\n" + b"".join(
        struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data)) for kind, data in chunks
    )


def _png_chunks(png: bytes) -> list[tuple[bytes, bytes]]:
    """The chunks of a PNG file, after checking its signature, the checksum of every chunk and that nothing follows the last one."""
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    chunks, position = [], 8
    while position < len(png):
        (length,) = struct.unpack(">I", png[position : position + 4])
        kind, data = png[position + 4 : position + 8], png[position + 8 : position + 8 + length]
        assert struct.unpack(">I", png[position + 8 + length : position + 12 + length])[0] == zlib.crc32(kind + data)
        chunks.append((kind, data))
        position += 12 + length
    assert position == len(png)
    return chunks


def _spec(*layers: dict[str, Any], **options: Any) -> MapSpec:  # noqa: ANN401
    return MapSpec.model_validate({"layers": list(layers), **options})


def _html(*layers: dict[str, Any], root: Path, **options: Any) -> str:  # noqa: ANN401
    return build_map(_spec(*layers, **options), root)[0].to_html()


@pytest.fixture
def csv_file(tmp_path: Path) -> Path:
    """A semicolon-separated table with coordinates, a name, a colour and a weight."""
    path = tmp_path / "points.csv"
    path.write_text("naam;lon;lat;kleur;gewicht\nAmsterdam;4.9;52.37;red;3\nUtrecht;5.12;52.09;;8\nNergens;;;blue;1\n", encoding="utf-8")
    return path


class TestSpecValidation:
    """Scenarios for a specification that is rejected before anything is built."""

    def test_unknown_field_is_rejected(self) -> None:
        """
        Scenario: A misspelled option is reported instead of ignored.

        Given: A markers layer with a field the specification does not know
        When: The specification is validated
        Then: Validation fails and names the field
        """
        with pytest.raises(ValidationError, match="colour"):
            _spec({"type": "markers", "points": [{"x": 5, "y": 52, "colour": "red"}]})

    @pytest.mark.parametrize(
        "layer",
        [
            {"type": "markers"},
            {"type": "markers", "points": [{"x": 5, "y": 52}], "file": {"path": "a.csv"}},
            {"type": "geojson"},
            {"type": "choropleth", "value_column": "v"},
            {"type": "heatmap"},
        ],
    )
    def test_layer_needs_exactly_one_data_source(self, layer: dict[str, Any]) -> None:
        """
        Scenario: A layer names no data, or both inline data and a file.

        Given: A layer with zero or two data sources
        When: The specification is validated
        Then: Validation fails and says exactly one is needed
        """
        with pytest.raises(ValidationError, match="exactly one of"):
            _spec(layer)

    def test_empty_basemap_list_is_rejected(self) -> None:
        """
        Scenario: The list of basemaps is empty.

        Given: A specification with basemap set to an empty list
        When: The specification is validated
        Then: Validation fails instead of the map builder
        """
        with pytest.raises(ValidationError, match="at least 1 item"):
            _spec({"type": "markers", "points": [{"x": 5, "y": 52}]}, basemap=[])

    def test_heatmap_point_needs_two_or_three_numbers(self) -> None:
        """
        Scenario: A heatmap point has the wrong length.

        Given: A heatmap point with a single number
        When: The specification is validated
        Then: Validation fails and shows the expected form
        """
        with pytest.raises(ValidationError, match=r"\[x, y\] or \[x, y, intensity\]"):
            _spec({"type": "heatmap", "points": [[5.0]]})


class TestPaths:
    """Scenarios for keeping file access inside the working directory."""

    def test_path_inside_root_is_resolved(self, tmp_path: Path) -> None:
        """
        Scenario: A relative path stays inside the working directory.

        Given: A working directory
        When: A relative path is resolved
        Then: The result is the absolute path inside that directory
        """
        assert resolve_path(tmp_path, "data/a.csv") == tmp_path.resolve() / "data" / "a.csv"

    @pytest.mark.parametrize("path", ["../secret.csv", "/etc/passwd", "data/../../x.csv"])
    def test_path_outside_root_is_refused(self, tmp_path: Path, path: str) -> None:
        """
        Scenario: A path leaves the working directory.

        Given: A working directory
        When: A path that points outside it is resolved
        Then: A MapSpecError says only files inside it can be used
        """
        with pytest.raises(MapSpecError, match="outside the working directory"):
            resolve_path(tmp_path, path)

    def test_symlink_out_of_root_is_refused(self, tmp_path: Path) -> None:
        """
        Scenario: A symlink inside the working directory points outside it.

        Given: A working directory holding a symlink to a file elsewhere
        When: The symlink is resolved
        Then: A MapSpecError is raised, because the target is what counts
        """
        root = tmp_path / "root"
        root.mkdir()
        outside = tmp_path / "outside.csv"
        outside.write_text("x,y\n1,2\n", encoding="utf-8")
        (root / "link.csv").symlink_to(outside)

        with pytest.raises(MapSpecError, match="outside the working directory"):
            resolve_path(root, "link.csv")


class TestGeoJsonNormalisation:
    """Scenarios for reading any GeoJSON object as WGS84 features."""

    def test_bare_geometry_becomes_a_feature(self) -> None:
        """
        Scenario: A bare geometry is passed instead of a FeatureCollection.

        Given: A GeoJSON Point
        When: It is normalised
        Then: One feature with empty properties is returned
        """
        features = to_wgs84_features({"type": "Point", "coordinates": [5.0, 52.0]})

        assert features == [{"type": "Feature", "properties": {}, "geometry": {"type": "Point", "coordinates": (5.0, 52.0)}}]

    def test_rd_new_is_detected_and_transformed(self) -> None:
        """
        Scenario: Coordinates in Dutch RD New come without a CRS.

        Given: A Feature at RD New (155000, 463000)
        When: It is normalised without a CRS
        Then: The coordinates are longitude and latitude near Amersfoort
        """
        feature = {"type": "Feature", "properties": {"n": 1}, "geometry": {"type": "Point", "coordinates": [155_000, 463_000]}}

        lon, lat = to_wgs84_features(feature)[0]["geometry"]["coordinates"]

        assert lon == pytest.approx(5.387, abs=0.01)
        assert lat == pytest.approx(52.155, abs=0.01)

    def test_features_without_geometry_are_left_out(self) -> None:
        """
        Scenario: A FeatureCollection holds a feature without a geometry.

        Given: Two features, one with a null geometry
        When: The collection is normalised
        Then: Only the feature with a geometry is returned
        """
        collection = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": None}, ZONES["features"][0]]}

        assert len(to_wgs84_features(collection)) == 1

    def test_geometry_collection_members_are_transformed(self) -> None:
        """
        Scenario: A GeometryCollection holds RD New coordinates.

        Given: A GeometryCollection with a point and a line in RD New
        When: It is normalised
        Then: Every member is in WGS84
        """
        collection = {
            "type": "GeometryCollection",
            "geometries": [
                {"type": "Point", "coordinates": [155_000, 463_000]},
                {"type": "LineString", "coordinates": [[155_000, 463_000], [155_400, 463_250]]},
            ],
        }

        point, line = to_wgs84_features(collection)[0]["geometry"]["geometries"]

        assert point["coordinates"][0] == pytest.approx(5.387, abs=0.01)
        assert line["coordinates"][1][1] == pytest.approx(52.157, abs=0.01)

    def test_non_geojson_is_refused(self) -> None:
        """
        Scenario: An object that is not GeoJSON is passed as data.

        Given: A dict without a GeoJSON type
        When: It is normalised
        Then: A MapSpecError names the type that was found
        """
        with pytest.raises(MapSpecError, match="Expected GeoJSON"):
            to_wgs84_features({"rows": []})

    def test_unknown_crs_is_reported_with_the_feature(self) -> None:
        """
        Scenario: The CRS given for the data does not exist.

        Given: A Point and a CRS name that pyproj does not know
        When: It is normalised
        Then: A MapSpecError names the feature and the CRS
        """
        with pytest.raises(MapSpecError, match=r"Feature 0 could not be read \(CRS EPSG:0"):
            to_wgs84_features({"type": "Point", "coordinates": [5.0, 52.0]}, "EPSG:0")


class TestFileLoading:
    """Scenarios for reading data files from the working directory."""

    def test_csv_with_common_column_names(self, tmp_path: Path, csv_file: Path) -> None:
        """
        Scenario: A CSV names its coordinates lon and lat and uses semicolons.

        Given: A semicolon-separated CSV with lon and lat columns and one row without coordinates
        When: It is loaded without naming any column
        Then: The rows with coordinates become point features carrying the other columns
        """
        features = load_features(FileSource(path=csv_file.name), tmp_path)

        assert [f["properties"]["naam"] for f in features] == ["Amsterdam", "Utrecht"]
        assert features[0]["geometry"] == {"type": "Point", "coordinates": (4.9, 52.37)}

    def test_csv_with_decimal_commas(self, tmp_path: Path) -> None:
        """
        Scenario: A Dutch export writes its numbers with a decimal comma.

        Given: A semicolon-separated CSV in RD New with decimal commas, a text column and a row without coordinates
        When: It is loaded
        Then: The coordinates and the other numbers are read as numbers, and text stays text
        """
        (tmp_path / "boringen.csv").write_text(
            "Naam;X;Y;Status;Diepte\nB-01;155000,5;463000,2;gereed;12,5\nB-02;155420,0;463250,7;gepland;30,0\nB-04;;;vervallen;\n", encoding="utf-8"
        )

        features = load_features(FileSource(path="boringen.csv"), tmp_path)

        assert len(features) == 2
        assert features[0]["geometry"]["coordinates"][0] == pytest.approx(5.387, abs=0.01)
        assert features[0]["properties"]["Diepte"] == 12.5
        assert features[0]["properties"]["Status"] == "gereed"

    def test_csv_with_whole_numbers_among_decimal_commas(self, tmp_path: Path) -> None:
        """
        Scenario: A column mixes whole numbers with numbers that have a decimal comma.

        Given: A semicolon-separated CSV where one x is written as 4 and the other as 5,5
        When: It is loaded
        Then: Both rows are read
        """
        (tmp_path / "punten.csv").write_text("x;y\n4;52\n5,5;52\n", encoding="utf-8")

        features = load_features(FileSource(path="punten.csv"), tmp_path)

        assert [f["geometry"]["coordinates"] for f in features] == [(4.0, 52.0), (5.5, 52.0)]

    def test_rows_without_coordinates_are_noted(self, tmp_path: Path) -> None:
        """
        Scenario: A table has a row without coordinates.

        Given: A CSV with two located rows and one row with empty coordinates
        When: A markers layer is built from it
        Then: Two markers are drawn and a note says one row was skipped
        """
        (tmp_path / "punten.csv").write_text("naam,lon,lat\nA,4.9,52.37\nB,,\nC,5.12,52.09\n", encoding="utf-8")

        _, summary, notes = build_map(_spec({"type": "markers", "file": {"path": "punten.csv"}}), tmp_path)

        assert summary == ["markers: 2 points"]
        assert notes == ["'punten.csv': skipped 1 of 3 rows without coordinates"]

    def test_shapefile_part_outside_the_working_directory_is_refused(self, tmp_path: Path) -> None:
        """
        Scenario: One of the files a Shapefile consists of is a link to a file elsewhere.

        Given: A Shapefile in the working directory whose .dbf links to a file outside it
        When: It is loaded
        Then: It is refused
        """
        root = tmp_path / "work"
        root.mkdir()
        gpd.GeoDataFrame({"naam": ["A"]}, geometry=[Point(4.9, 52.37)], crs="EPSG:4326").to_file(root / "punten.shp")
        outside = tmp_path / "geheim.dbf"
        (root / "punten.dbf").rename(outside)
        (root / "punten.dbf").symlink_to(outside)

        with pytest.raises(MapSpecError, match="outside the working directory"):
            load_features(FileSource(path="punten.shp"), root)

    def test_comma_separated_csv_keeps_quoted_numbers_as_text(self, tmp_path: Path) -> None:
        """
        Scenario: A comma-separated file holds a quoted value with a comma in it.

        Given: A comma-separated CSV with a quoted "1,5" in a text column
        When: It is loaded
        Then: The value is left as text, because the comma may be a thousands separator
        """
        (tmp_path / "en.csv").write_text('name,lon,lat,code\nA,4.9,52.37,"1,5"\n', encoding="utf-8")

        assert load_features(FileSource(path="en.csv"), tmp_path)[0]["properties"]["code"] == "1,5"

    def test_csv_without_any_located_row_shows_the_first_row(self, tmp_path: Path) -> None:
        """
        Scenario: The coordinate columns are found but hold nothing usable.

        Given: A CSV whose x and y columns hold text
        When: It is loaded
        Then: A MapSpecError names the columns and shows the first row
        """
        (tmp_path / "text.csv").write_text("name,x,y\nA,east,north\n", encoding="utf-8")

        with pytest.raises(MapSpecError, match=r"No row of 'text\.csv' has a usable geometry in 'x' and 'y'\. First row: \{'name': 'A'"):
            load_features(FileSource(path="text.csv"), tmp_path)

    def test_csv_with_named_columns_and_crs(self, tmp_path: Path) -> None:
        """
        Scenario: A CSV has its own column names and a CRS that cannot be detected.

        Given: A CSV with columns oost and noord in UTM zone 31N
        When: It is loaded with x_column, y_column and crs
        Then: The point is transformed to WGS84
        """
        (tmp_path / "utm.csv").write_text("oost,noord\n629000,5803000\n", encoding="utf-8")

        features = load_features(FileSource(path="utm.csv", x_column="oost", y_column="noord", crs="EPSG:32631"), tmp_path)

        lon, lat = features[0]["geometry"]["coordinates"]
        assert (lon, lat) == (pytest.approx(4.9, abs=0.05), pytest.approx(52.36, abs=0.05))

    def test_csv_with_wkt_column(self, tmp_path: Path) -> None:
        """
        Scenario: A CSV holds its geometries as WKT.

        Given: A CSV with a geometry column of WKT and one empty cell
        When: It is loaded
        Then: The WKT column is found by name and the row without WKT is left out
        """
        (tmp_path / "lines.csv").write_text('id,geometry\n1,"LINESTRING (4.9 52.37, 5.12 52.09)"\n2,\n', encoding="utf-8")

        features = load_features(FileSource(path="lines.csv"), tmp_path)

        assert [f["geometry"]["type"] for f in features] == ["LineString"]

    def test_csv_with_invalid_wkt_names_the_row(self, tmp_path: Path) -> None:
        """
        Scenario: A WKT cell cannot be parsed.

        Given: A CSV whose second row holds text that is not WKT
        When: It is loaded with wkt_column
        Then: A MapSpecError names the row and the column
        """
        (tmp_path / "bad.csv").write_text('id,shape\n1,"POINT (4.9 52.37)"\n2,not wkt\n', encoding="utf-8")

        with pytest.raises(MapSpecError, match=r"Row 2 of 'bad\.csv' has no valid WKT in 'shape'"):
            load_features(FileSource(path="bad.csv", wkt_column="shape"), tmp_path)

    def test_csv_without_coordinates_lists_the_columns(self, tmp_path: Path) -> None:
        """
        Scenario: A CSV has no column that looks like a coordinate.

        Given: A CSV with columns name and value
        When: It is loaded
        Then: A MapSpecError lists the available columns
        """
        (tmp_path / "plain.csv").write_text("name,value\na,1\n", encoding="utf-8")

        with pytest.raises(MapSpecError, match=r"No coordinates found.*\['name', 'value'\]"):
            load_features(FileSource(path="plain.csv"), tmp_path)

    def test_csv_with_unknown_column_lists_the_columns(self, tmp_path: Path, csv_file: Path) -> None:
        """
        Scenario: The specification names a column the CSV does not have.

        Given: A CSV with lon and lat columns
        When: It is loaded with x_column set to a name that is not there
        Then: A MapSpecError names the column and lists the available ones
        """
        with pytest.raises(MapSpecError, match="Column 'easting' not found"):
            load_features(FileSource(path=csv_file.name, x_column="easting"), tmp_path)

    def test_geojson_file_in_rd_new_without_crs(self, tmp_path: Path) -> None:
        """
        Scenario: A GeoJSON file holds RD New coordinates and says nothing about its CRS.

        Given: A GeoJSON file with a point at RD New (155000, 463000)
        When: It is loaded
        Then: The point is detected as RD New and transformed
        """
        (tmp_path / "rd.geojson").write_text(json.dumps({"type": "Point", "coordinates": [155_000, 463_000]}), encoding="utf-8")

        lon, _ = load_features(FileSource(path="rd.geojson"), tmp_path)[0]["geometry"]["coordinates"]

        assert lon == pytest.approx(5.387, abs=0.01)

    def test_geojson_file_with_declared_crs(self, tmp_path: Path) -> None:
        """
        Scenario: An older GeoJSON file names its CRS in a crs member.

        Given: A GeoJSON file in UTM zone 31N that declares EPSG:32631
        When: It is loaded
        Then: The declared CRS is used for the transformation
        """
        data = {"type": "Point", "coordinates": [629_000, 5_803_000], "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::32631"}}}
        (tmp_path / "utm.json").write_text(json.dumps(data), encoding="utf-8")

        lon, _ = load_features(FileSource(path="utm.json"), tmp_path)[0]["geometry"]["coordinates"]

        assert lon == pytest.approx(4.9, abs=0.05)

    def test_json_file_that_is_not_an_object(self, tmp_path: Path) -> None:
        """
        Scenario: A JSON file holds a list instead of GeoJSON.

        Given: A .json file containing a list
        When: It is loaded
        Then: A MapSpecError says it is not GeoJSON
        """
        (tmp_path / "rows.json").write_text("[1, 2]", encoding="utf-8")

        with pytest.raises(MapSpecError, match="is JSON but not GeoJSON"):
            load_features(FileSource(path="rows.json"), tmp_path)

    def test_geopackage_is_reprojected(self, tmp_path: Path) -> None:
        """
        Scenario: A GeoPackage stores its data in RD New.

        Given: A GeoPackage in EPSG:28992 with a timestamp column
        When: It is loaded
        Then: The geometry is in WGS84 and the timestamp is plain text
        """
        frame = gpd.GeoDataFrame(
            {"name": ["CPT-01"], "when": gpd.pd.to_datetime(["2024-01-02"])}, geometry=[Point(155_000, 463_000)], crs="EPSG:28992"
        )
        frame.to_file(tmp_path / "cpt.gpkg", driver="GPKG")

        feature = load_features(FileSource(path="cpt.gpkg"), tmp_path)[0]

        assert feature["geometry"]["coordinates"][0] == pytest.approx(5.387, abs=0.01)
        assert feature["properties"]["name"] == "CPT-01"
        assert isinstance(feature["properties"]["when"], str)

    def test_geopackage_crs_can_be_overridden(self, tmp_path: Path) -> None:
        """
        Scenario: A file is labelled with the wrong CRS.

        Given: A GeoPackage that says WGS84 but holds RD New coordinates
        When: It is loaded with crs set to EPSG:28992
        Then: The override is used
        """
        gpd.GeoDataFrame({"n": [1]}, geometry=[Point(155_000, 463_000)], crs="EPSG:4326").to_file(tmp_path / "wrong.gpkg", driver="GPKG")

        feature = load_features(FileSource(path="wrong.gpkg", crs="EPSG:28992"), tmp_path)[0]

        assert feature["geometry"]["coordinates"][0] == pytest.approx(5.387, abs=0.01)

    @pytest.mark.filterwarnings("ignore:'crs' was not provided:UserWarning")
    def test_vector_file_without_crs_is_auto_detected(self, tmp_path: Path) -> None:
        """
        Scenario: A vector file carries no CRS at all.

        Given: A GeoPackage without a CRS holding RD New coordinates
        When: It is loaded
        Then: RD New is detected from the coordinates
        """
        gpd.GeoDataFrame({"n": [1]}, geometry=[Point(155_000, 463_000)]).to_file(tmp_path / "nocrs.gpkg", driver="GPKG")

        feature = load_features(FileSource(path="nocrs.gpkg"), tmp_path)[0]

        assert feature["geometry"]["coordinates"][0] == pytest.approx(5.387, abs=0.01)

    def test_virtual_dataset_is_refused_whatever_its_name(self, tmp_path: Path) -> None:
        """
        Scenario: A GDAL virtual dataset in the working directory points at a file outside it.

        Given: A file named like a GeoPackage whose content is a VRT referring to a file elsewhere
        When: It is loaded
        Then: A MapSpecError refuses it before anything is opened
        """
        vrt = '<OGRVRTDataSource><OGRVRTLayer name="x"><SrcDataSource>/etc/passwd</SrcDataSource></OGRVRTLayer></OGRVRTDataSource>'
        (tmp_path / "innocent.gpkg").write_text(vrt, encoding="utf-8")

        with (
            patch("mapyta.mcp.builder.gpd.read_file") as read_file,
            pytest.raises(MapSpecError, match="virtual dataset"),
        ):
            load_features(FileSource(path="innocent.gpkg"), tmp_path)
        read_file.assert_not_called()

    @pytest.mark.parametrize("name", ["layers.vrt", "data.xlsx", "noextension"])
    def test_unsupported_format_lists_the_supported_ones(self, tmp_path: Path, name: str) -> None:
        """
        Scenario: A file is of a kind the server does not read.

        Given: A file with a suffix outside the supported formats
        When: It is loaded
        Then: A MapSpecError lists the supported formats
        """
        (tmp_path / name).write_text("x", encoding="utf-8")

        with pytest.raises(MapSpecError, match=r"is not a supported format\. Supported: \['\.csv', '\.fgb'"):
            load_features(FileSource(path=name), tmp_path)

    def test_missing_file_is_reported(self, tmp_path: Path) -> None:
        """
        Scenario: The file named in the specification does not exist.

        Given: An empty working directory
        When: A file is loaded
        Then: A MapSpecError says the file was not found
        """
        with pytest.raises(MapSpecError, match=r"File 'nope\.csv' not found"):
            load_features(FileSource(path="nope.csv"), tmp_path)

    def test_unreadable_file_is_reported(self, tmp_path: Path) -> None:
        """
        Scenario: A file is not geographic data.

        Given: A .gpkg file with arbitrary bytes
        When: It is loaded
        Then: A MapSpecError says the file could not be read
        """
        (tmp_path / "broken.gpkg").write_bytes(b"not a geopackage")

        with pytest.raises(MapSpecError, match=r"Could not read 'broken\.gpkg'"):
            load_features(FileSource(path="broken.gpkg"), tmp_path)


class TestInspectFile:
    """Scenarios for describing a data file before mapping it."""

    def test_table_with_coordinates(self, tmp_path: Path, csv_file: Path) -> None:
        """
        Scenario: A CSV with coordinates is inspected.

        Given: A CSV with two located rows
        When: It is inspected
        Then: The feature count, geometry type, bounds and an example per column are returned
        """
        info = inspect_file(csv_file.name, tmp_path)

        assert info["features"] == 2
        assert info["rows"] == 3
        assert info["note"] == "1 rows have no coordinates and will not be drawn"
        assert info["geometry_types"] == ["Point"]
        assert info["bounds_wgs84"] == {"min_lon": 4.9, "min_lat": 52.09, "max_lon": 5.12, "max_lat": 52.37}
        assert info["columns"] == {"naam": "Amsterdam", "lon": 4.9, "lat": 52.37, "kleur": "red", "gewicht": 3}

    def test_table_without_coordinates_is_still_described(self, tmp_path: Path) -> None:
        """
        Scenario: A CSV without coordinates is inspected.

        Given: A CSV with columns name and value
        When: It is inspected
        Then: The columns are returned together with the reason no geometry was found
        """
        (tmp_path / "plain.csv").write_text("name,value\na,1\nb,2\n", encoding="utf-8")

        info = inspect_file("plain.csv", tmp_path)

        assert info["rows"] == 2
        assert info["columns"] == {"name": "a", "value": 1}
        assert "No coordinates found" in info["geometry"]

    def test_vector_file(self, tmp_path: Path) -> None:
        """
        Scenario: A GeoJSON file is inspected.

        Given: A GeoJSON file with two polygons
        When: It is inspected
        Then: The geometry type and the properties are returned
        """
        (tmp_path / "zones.geojson").write_text(json.dumps(ZONES), encoding="utf-8")

        info = inspect_file("zones.geojson", tmp_path)

        assert info["geometry_types"] == ["Polygon"]
        assert info["columns"] == {"name": "A", "score": 1.0, "use": "park"}

    def test_file_without_features_has_no_bounds(self, tmp_path: Path) -> None:
        """
        Scenario: A file holds no features.

        Given: An empty FeatureCollection
        When: It is inspected
        Then: The feature count is zero and there are no bounds
        """
        (tmp_path / "empty.geojson").write_text('{"type": "FeatureCollection", "features": []}', encoding="utf-8")

        info = inspect_file("empty.geojson", tmp_path)

        assert info["features"] == 0
        assert info["bounds_wgs84"] is None

    def test_missing_file_is_reported(self, tmp_path: Path) -> None:
        """
        Scenario: The file to inspect does not exist.

        Given: An empty working directory
        When: A file is inspected
        Then: A MapSpecError says the file was not found
        """
        with pytest.raises(MapSpecError, match=r"File 'nope\.csv' not found"):
            inspect_file("nope.csv", tmp_path)

    def test_unreadable_table_is_reported(self, tmp_path: Path) -> None:
        """
        Scenario: A CSV cannot be parsed.

        Given: An empty .csv file
        When: It is inspected
        Then: A MapSpecError says the file could not be read
        """
        (tmp_path / "empty.csv").write_text("", encoding="utf-8")

        with pytest.raises(MapSpecError, match=r"Could not read 'empty\.csv'"):
            inspect_file("empty.csv", tmp_path)


class TestLayers:
    """Scenarios for each layer type of the specification."""

    def test_inline_markers(self, tmp_path: Path) -> None:
        """
        Scenario: Markers are given inline, one of them without a colour.

        Given: A markers layer with two points, captions and one colour
        When: The map is built
        Then: Both captions and the colour are in the map, and the summary counts two points
        """
        layer = {
            "type": "markers",
            "marker": "fa-house",
            "points": [
                {"x": 4.9, "y": 52.37, "caption": "Amsterdam", "color": "#c0392b", "tooltip": "**A**"},
                {"x": 5.12, "y": 52.09, "caption": "Utrecht"},
            ],
        }

        m, summary, notes = build_map(_spec(layer), tmp_path)

        html = m.to_html()
        assert "Amsterdam" in html
        assert "Utrecht" in html
        assert "#c0392b" in html
        assert summary == ["markers: 2 points"]
        assert notes == []

    def test_inline_markers_in_rd_new(self, tmp_path: Path) -> None:
        """
        Scenario: Inline markers are in RD New.

        Given: A marker at RD New (155000, 463000)
        When: The map is built
        Then: The exported feature is in WGS84
        """
        m, _, _ = build_map(_spec({"type": "markers", "points": [{"x": 155_000, "y": 463_000}]}), tmp_path)

        lon, lat = m.to_geojson()["features"][0]["geometry"]["coordinates"]
        assert (lon, lat) == (pytest.approx(5.387, abs=0.01), pytest.approx(52.155, abs=0.01))

    def test_empty_inline_markers_are_refused(self, tmp_path: Path) -> None:
        """
        Scenario: A markers layer has an empty list of points.

        Given: A markers layer with points set to an empty list
        When: The map is built
        Then: A MapSpecError says the list is empty
        """
        with pytest.raises(MapSpecError, match="empty 'points' list"):
            build_map(_spec({"type": "markers", "points": []}), tmp_path)

    def test_markers_from_file_with_columns(self, tmp_path: Path, csv_file: Path) -> None:
        """
        Scenario: Markers are read from a CSV, clustered, with columns for the text and colour.

        Given: A CSV and a markers layer naming its caption, tooltip, popup and colour columns
        When: The map is built
        Then: The names are in the map and the summary says the layer is clustered
        """
        layer = {
            "type": "markers",
            "file": {"path": csv_file.name},
            "caption_column": "naam",
            "tooltip_column": "naam",
            "popup_column": "gewicht",
            "color_column": "kleur",
            "cluster": True,
            "name": "Steden",
        }

        m, summary, _ = build_map(_spec(layer), tmp_path)

        assert "Amsterdam" in m.to_html()
        assert summary == ["markers: 2 points (clustered)"]

    STATUS_CSV = "naam,lon,lat,status\nA,4.90,52.37,gereed\nB,5.12,52.09,gepland\nC,4.47,51.92,gereed\nD,5.10,52.00,\n"

    def test_markers_colored_by_a_column(self, tmp_path: Path) -> None:
        """
        Scenario: Markers from a file are colored by a category column.

        Given: A CSV with a status per row, one of them empty
        When: A markers layer is built with color_by set to that column and a color chosen for one status
        Then: The chosen color is used, the other status gets a palette color, and a legend names both
        """
        (tmp_path / "punten.csv").write_text(self.STATUS_CSV, encoding="utf-8")
        layer = {"type": "markers", "file": {"path": "punten.csv"}, "color_by": "status", "color_map": {"gereed": "#27ae60"}}

        m, summary, _ = build_map(_spec(layer), tmp_path)

        html = m.get_standalone_html()
        assert summary == ["markers: 4 points colored by 'status' (gereed #27ae60, gepland #1f77b4)"]
        assert html.count("#27ae60") >= 3
        assert "#1f77b4" in html
        assert "gepland" in html
        assert ">status<" in html

    def test_color_by_gives_every_value_a_color(self, tmp_path: Path) -> None:
        """
        Scenario: A category column has more values than the palette has colors.

        Given: A CSV with twelve different types
        When: A markers layer is colored by type
        Then: Every type has a color of its own, in the legend and on a marker
        """
        rows = "".join(f"{4.9 + i / 100},52.37,type-{i}\n" for i in range(12))
        (tmp_path / "punten.csv").write_text("lon,lat,type\n" + rows, encoding="utf-8")

        m, summary, _ = build_map(_spec({"type": "markers", "file": {"path": "punten.csv"}, "color_by": "type"}), tmp_path)

        html = m.get_standalone_html()
        legend = dict(re.findall(r'style="background:(#[0-9a-f]{6});"></span>(type-\d+)<', html))
        assert "type-0 #1f77b4, type-1 #ff7f0e" in summary[0]
        assert sorted(legend.values()) == sorted(f"type-{i}" for i in range(12))
        assert len(legend) == 12
        assert all(html.count(color) >= 2 for color in legend)

    def test_color_map_entries_for_absent_values_reserve_no_color(self, tmp_path: Path) -> None:
        """
        Scenario: color_map names a value the file does not have.

        Given: A CSV with two statuses and a color map that gives the first palette color to a third status
        When: A markers layer is colored by status
        Then: The first palette color is still handed out, and the absent status is not in the legend
        """
        (tmp_path / "punten.csv").write_text(self.STATUS_CSV, encoding="utf-8")
        layer = {"type": "markers", "file": {"path": "punten.csv"}, "color_by": "status", "color_map": {"vervallen": "#1F77B4"}}

        m, _, _ = build_map(_spec(layer), tmp_path)

        html = m.get_standalone_html()
        assert "#1f77b4" in html
        assert "vervallen" not in html

    def test_color_map_color_is_not_handed_out_twice(self, tmp_path: Path) -> None:
        """
        Scenario: color_map gives a value a color from the default palette, written in capitals.

        Given: A CSV with two statuses and a color map that gives the second one the first palette color
        When: A markers layer is colored by status
        Then: The other status gets the next palette color
        """
        (tmp_path / "punten.csv").write_text(self.STATUS_CSV, encoding="utf-8")
        layer = {"type": "markers", "file": {"path": "punten.csv"}, "color_by": "status", "color_map": {"gepland": "#1F77B4"}}

        m, _, _ = build_map(_spec(layer), tmp_path)

        html = m.get_standalone_html()
        assert "#ff7f0e" in html
        assert "#1f77b4" not in html

    def test_color_by_an_empty_column_draws_the_markers_without_a_legend(self, tmp_path: Path) -> None:
        """
        Scenario: The color_by column has no value on any row.

        Given: A CSV whose status column is empty
        When: A markers layer is colored by status
        Then: The markers are drawn and the summary says the column is empty
        """
        (tmp_path / "punten.csv").write_text("naam,lon,lat,status\nA,4.90,52.37,\nB,5.12,52.09,\n", encoding="utf-8")

        _, summary, _ = build_map(_spec({"type": "markers", "file": {"path": "punten.csv"}, "color_by": "status"}), tmp_path)

        assert summary == ["markers: 2 points; 'status' is empty, so all have the default color"]

    def test_legends_of_colored_layers_do_not_cover_each_other(self, tmp_path: Path) -> None:
        """
        Scenario: A map has two layers colored by a column and a legend of its own.

        Given: Two markers layers with color_by and a map legend in the bottom right corner
        When: The map is built
        Then: The three legends each sit in a corner of their own
        """
        (tmp_path / "punten.csv").write_text(self.STATUS_CSV, encoding="utf-8")
        layer = {"type": "markers", "file": {"path": "punten.csv"}, "color_by": "status"}
        legend = {"entries": [{"color": "red", "label": "Project"}]}

        with patch.object(Map, "add_legend", autospec=True, side_effect=Map.add_legend) as add_legend:
            build_map(_spec(layer, {**layer, "color_by": "naam"}, legend=legend), tmp_path)

        assert [call.kwargs["position"] for call in add_legend.call_args_list] == ["topright", "topleft", "bottomright"]

    def test_a_colored_layer_without_a_free_corner_gets_no_legend(self, tmp_path: Path) -> None:
        """
        Scenario: A map has more layers colored by a column than corners for their legends.

        Given: Four markers layers with color_by
        When: The map is built
        Then: Three get a legend, none of them bottom left, and the summary of the fourth says it has none and names its colors
        """
        (tmp_path / "punten.csv").write_text(self.STATUS_CSV, encoding="utf-8")
        layer = {"type": "markers", "file": {"path": "punten.csv"}, "color_by": "status"}

        with patch.object(Map, "add_legend", autospec=True, side_effect=Map.add_legend) as add_legend:
            _, summary, _ = build_map(_spec(layer, layer, layer, layer), tmp_path)

        assert [call.kwargs["position"] for call in add_legend.call_args_list] == ["bottomright", "topright", "topleft"]
        assert "without a legend" not in summary[2]
        assert summary[3] == (
            "markers: 4 points colored by 'status' (gereed #1f77b4, gepland #ff7f0e), "
            "without a legend: the corners of the map are taken by the legends of other layers"
        )

    def test_color_by_refuses_a_column_that_is_not_a_category(self, tmp_path: Path) -> None:
        """
        Scenario: color_by names a column with a different value on every row.

        Given: A CSV with thirteen different names
        When: A markers layer is colored by name
        Then: It is refused with the number of values and a hint
        """
        rows = "".join(f"{4.9 + i / 100},52.37,naam-{i}\n" for i in range(13))
        (tmp_path / "punten.csv").write_text("lon,lat,naam\n" + rows, encoding="utf-8")

        with pytest.raises(MapSpecError, match="'naam' has 13 different values, too many to color by"):
            build_map(_spec({"type": "markers", "file": {"path": "punten.csv"}, "color_by": "naam"}), tmp_path)

    def test_color_by_with_unknown_column_lists_the_columns(self, tmp_path: Path) -> None:
        """
        Scenario: color_by names a column the file does not have.

        Given: A CSV without a 'soort' column
        When: A markers layer is colored by 'soort'
        Then: The error names the columns that exist
        """
        (tmp_path / "punten.csv").write_text(self.STATUS_CSV, encoding="utf-8")

        with pytest.raises(MapSpecError, match="status"):
            build_map(_spec({"type": "markers", "file": {"path": "punten.csv"}, "color_by": "soort"}), tmp_path)

    @pytest.mark.parametrize(
        ("layer", "message"),
        [
            ({"points": [{"x": 4.9, "y": 52.37}], "color_by": "status"}, "give inline points their own 'color'"),
            ({"file": {"path": "p.csv"}, "color_by": "status", "color_column": "kleur"}, "not both"),
            ({"file": {"path": "p.csv"}, "color_map": {"a": "red"}}, "'color_map' needs 'color_by'"),
        ],
    )
    def test_color_by_combinations_that_make_no_sense_are_refused(self, layer: dict[str, Any], message: str) -> None:
        """
        Scenario: color_by is combined with options it cannot work with.

        Given: A markers layer with inline points, a color column, or a color map without color_by
        When: The specification is validated
        Then: It is refused with a message that says what to change
        """
        with pytest.raises(ValidationError, match=message):
            _spec({"type": "markers", **layer})

    def test_markers_from_file_skip_other_geometries(self, tmp_path: Path) -> None:
        """
        Scenario: A file for a markers layer holds more than points.

        Given: A GeoJSON file with one point and one polygon
        When: A markers layer is built from it
        Then: The point is drawn and a note says one feature was skipped
        """
        collection = {
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "properties": {}, "geometry": {"type": "Point", "coordinates": [5, 52]}}, ZONES["features"][0]],
        }
        (tmp_path / "mixed.geojson").write_text(json.dumps(collection), encoding="utf-8")

        _, summary, notes = build_map(_spec({"type": "markers", "file": {"path": "mixed.geojson"}}), tmp_path)

        assert summary == ["markers: 1 points"]
        assert notes == ["markers: skipped 1 features that are not points"]

    def test_markers_from_file_without_points_are_refused(self, tmp_path: Path) -> None:
        """
        Scenario: A file for a markers layer holds no points.

        Given: A GeoJSON file with polygons only
        When: A markers layer is built from it
        Then: A MapSpecError says there are no point features
        """
        (tmp_path / "zones.geojson").write_text(json.dumps(ZONES), encoding="utf-8")

        with pytest.raises(MapSpecError, match="no point features"):
            build_map(_spec({"type": "markers", "file": {"path": "zones.geojson"}}), tmp_path)

    def test_markers_with_unknown_column_list_the_columns(self, tmp_path: Path, csv_file: Path) -> None:
        """
        Scenario: A markers layer names a column the file does not have.

        Given: A CSV and a markers layer with caption_column set to a missing name
        When: The map is built
        Then: A MapSpecError lists the available columns
        """
        with pytest.raises(MapSpecError, match=r"refers to \['name'\].*'naam'"):
            build_map(_spec({"type": "markers", "file": {"path": csv_file.name}, "caption_column": "name"}), tmp_path)

    def test_shapes_with_layer_and_own_style(self, tmp_path: Path) -> None:
        """
        Scenario: Shapes share a layer style and one overrides it.

        Given: A shapes layer with a green stroke, holding a line and a polygon with a red stroke and fill
        When: The map is built
        Then: Both colours and the tooltip are in the map
        """
        layer = {
            "type": "shapes",
            "stroke": {"color": "#27ae60"},
            "shapes": [
                {"wkt": "LINESTRING (4.9 52.37, 5.12 52.09)", "tooltip": "**Route**"},
                {
                    "wkt": "POLYGON ((4.8 52.3, 4.9 52.3, 4.9 52.4, 4.8 52.3))",
                    "stroke": {"color": "#c0392b"},
                    "fill": {"color": "#c0392b", "opacity": 0.5},
                },
            ],
        }

        html = _html(layer, root=tmp_path)

        assert "#27ae60" in html
        assert "#c0392b" in html
        assert "Route" in html

    def test_shape_with_invalid_wkt_names_the_shape(self, tmp_path: Path) -> None:
        """
        Scenario: A shape holds text that is not WKT.

        Given: A shapes layer whose second shape is not WKT
        When: The map is built
        Then: A MapSpecError names the shape by its position
        """
        layer = {"type": "shapes", "shapes": [{"wkt": "POINT (5 52)"}, {"wkt": "LINE 1 2"}]}

        with pytest.raises(MapSpecError, match="Shape 1 has no valid WKT"):
            build_map(_spec(layer), tmp_path)

    def test_geojson_with_style_and_hover_fields(self, tmp_path: Path) -> None:
        """
        Scenario: Inline GeoJSON is drawn in one style with a hover field only some features have.

        Given: A geojson layer with a dashed stroke, a fill and a hover field one feature lacks
        When: The map is built
        Then: The style reaches the map and the field is filled in where it was missing
        """
        layer = {
            "type": "geojson",
            "data": ZONES,
            "hover_fields": ["name", "use"],
            "stroke": {"color": "#8e44ad", "dash_array": "4 4"},
            "fill": {"color": "#f1c40f", "opacity": 0.6},
        }

        m, summary, _ = build_map(_spec(layer), tmp_path)

        html = m.to_html()
        assert "#8e44ad" in html
        assert "#f1c40f" in html
        assert "4 4" in html
        assert summary == ["geojson: 2 features"]

    def test_geojson_from_file_without_style(self, tmp_path: Path) -> None:
        """
        Scenario: A geojson layer reads a file and sets no style.

        Given: A GeoJSON file with two polygons
        When: A geojson layer is built from it
        Then: Both features are drawn
        """
        (tmp_path / "zones.geojson").write_text(json.dumps(ZONES), encoding="utf-8")

        m, summary, _ = build_map(_spec({"type": "geojson", "file": {"path": "zones.geojson"}}), tmp_path)

        assert summary == ["geojson: 2 features"]
        assert "#3388ff" in m.to_html()

    def test_geojson_without_features_is_refused(self, tmp_path: Path) -> None:
        """
        Scenario: A geojson layer has nothing to draw.

        Given: An empty FeatureCollection
        When: The map is built
        Then: A MapSpecError says the layer has no features
        """
        with pytest.raises(MapSpecError, match="geojson layer has no features"):
            build_map(_spec({"type": "geojson", "data": {"type": "FeatureCollection", "features": []}}), tmp_path)

    def test_geojson_with_unknown_hover_field_lists_the_properties(self, tmp_path: Path) -> None:
        """
        Scenario: A hover field is not a property of the data.

        Given: A geojson layer with a hover field no feature has
        When: The map is built
        Then: A MapSpecError lists the available properties
        """
        with pytest.raises(MapSpecError, match=r"refers to \['naam'\].*\['name', 'score', 'use'\]"):
            build_map(_spec({"type": "geojson", "data": ZONES, "hover_fields": ["naam"]}), tmp_path)

    def test_numeric_choropleth(self, tmp_path: Path) -> None:
        """
        Scenario: Polygons are coloured by a number without naming a join key.

        Given: A choropleth layer on the score property with a palette and a legend name
        When: The map is built
        Then: The legend name is in the map and both features are coloured
        """
        layer = {
            "type": "choropleth",
            "data": ZONES,
            "value_column": "score",
            "palette": "blues",
            "legend_name": "Score per zone",
            "hover_fields": ["name"],
        }

        m, summary, _ = build_map(_spec(layer), tmp_path)

        assert "Score per zone" in m.to_html()
        assert summary == ["choropleth: 2 features colored by 'score'"]

    def test_choropleth_keeps_a_property_named_like_the_join_key(self, tmp_path: Path) -> None:
        """
        Scenario: The data has a property with the name the server joins on.

        Given: Features whose _mapyta_id property holds the values to color by
        When: A choropleth is built on that property
        Then: The values are untouched and the join uses another name
        """
        collection = {
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "properties": {"_mapyta_id": value}, "geometry": SQUARE} for value in (10.0, 90.0)],
        }

        m, _, _ = build_map(_spec({"type": "choropleth", "data": collection, "value_column": "_mapyta_id"}), tmp_path)

        properties = [feature["properties"] for feature in m.to_geojson()["features"]]
        assert [p["_mapyta_id"] for p in properties] == [10.0, 90.0]
        assert [p["_mapyta_id_"] for p in properties] == ["0", "1"]

    def test_choropleth_with_unknown_value_column(self, tmp_path: Path) -> None:
        """
        Scenario: The value column is not a property of the data.

        Given: A choropleth layer on a property no feature has
        When: The map is built
        Then: A MapSpecError lists the available properties
        """
        with pytest.raises(MapSpecError, match=r"choropleth layer refers to \['density'\]"):
            build_map(_spec({"type": "choropleth", "data": ZONES, "value_column": "density"}), tmp_path)

    def test_inline_heatmap_with_and_without_intensity(self, tmp_path: Path) -> None:
        """
        Scenario: Heatmap points are given inline as x, y and an optional intensity.

        Given: A heatmap layer with a weighted and an unweighted point
        When: The map is built
        Then: The points reach the map as latitude, longitude and intensity
        """
        m, summary, _ = build_map(_spec({"type": "heatmap", "points": [[4.9, 52.37, 3], [5.12, 52.09]]}), tmp_path)

        html = m.to_html()
        assert "[52.37, 4.9, 3.0]" in html
        assert "[52.09, 5.12, 1.0]" in html
        assert summary == ["heatmap: 2 points"]

    def test_empty_inline_heatmap_is_refused(self, tmp_path: Path) -> None:
        """
        Scenario: A heatmap layer has an empty list of points.

        Given: A heatmap layer with points set to an empty list
        When: The map is built
        Then: A MapSpecError says the list is empty
        """
        with pytest.raises(MapSpecError, match="empty 'points' list"):
            build_map(_spec({"type": "heatmap", "points": []}), tmp_path)

    def test_heatmap_from_file_with_intensity_column(self, tmp_path: Path, csv_file: Path) -> None:
        """
        Scenario: A heatmap reads its points and weights from a CSV.

        Given: A CSV with a numeric column
        When: A heatmap layer is built with that column as intensity
        Then: The weights reach the map
        """
        m, summary, _ = build_map(_spec({"type": "heatmap", "file": {"path": csv_file.name}, "intensity_column": "gewicht"}), tmp_path)

        assert "[52.09, 5.12, 8.0]" in m.to_html()
        assert summary == ["heatmap: 2 points"]

    def test_heatmap_from_file_without_intensity(self, tmp_path: Path, csv_file: Path) -> None:
        """
        Scenario: A heatmap reads unweighted points from a CSV.

        Given: A CSV with coordinates
        When: A heatmap layer is built without an intensity column
        Then: Every point counts the same
        """
        m, _, _ = build_map(_spec({"type": "heatmap", "file": {"path": csv_file.name}}), tmp_path)

        assert "[52.09, 5.12]" in m.to_html()

    def test_labels_with_css(self, tmp_path: Path) -> None:
        """
        Scenario: Text is placed on the map with its own CSS.

        Given: A labels layer with one text and a colour
        When: The map is built
        Then: The text and the colour are in the map
        """
        html = _html({"type": "labels", "labels": [{"x": 5.0, "y": 52.2, "text": "Bouwkuip"}], "css": {"color": "#d35400"}}, root=tmp_path)

        assert "Bouwkuip" in html
        assert "#d35400" in html

    @pytest.mark.parametrize(
        ("layer", "message"),
        [
            ({"type": "heatmap", "points": [[5.0, 52.0]], "crs": "EPSG:0"}, "heatmap points could not be transformed"),
            ({"type": "labels", "labels": [{"x": 5.0, "y": 52.0, "text": "a"}], "crs": "EPSG:0"}, "label positions could not be transformed"),
        ],
    )
    def test_unknown_crs_is_reported(self, tmp_path: Path, layer: dict[str, Any], message: str) -> None:
        """
        Scenario: A layer names a CRS that does not exist.

        Given: A layer with crs set to an unknown code
        When: The map is built
        Then: A MapSpecError says the coordinates could not be transformed
        """
        with pytest.raises(MapSpecError, match=message):
            build_map(_spec(layer), tmp_path)


class TestMapFrame:
    """Scenarios for what surrounds the layers: groups, legend, basemap and view."""

    POINT: dict[str, Any] = {"type": "markers", "points": [{"x": 4.9, "y": 52.37}]}  # noqa: RUF012

    def test_groups_get_a_layer_control(self, tmp_path: Path) -> None:
        """
        Scenario: Layers are put in named groups.

        Given: Three layers, two sharing a group and one in another
        When: The map is built
        Then: Each group exists once, the summary names the groups, and a layer control is added
        """
        layers = [{**self.POINT, "group": "Steden"}, {**self.POINT, "group": "Dorpen"}, {**self.POINT, "group": "Steden"}, self.POINT]

        m, summary, _ = build_map(_spec(*layers), tmp_path)

        html = m.get_standalone_html()
        assert html.count('"Steden" :') == 1
        assert html.count('"Dorpen" :') == 1
        assert summary[0] == "markers: 1 points [group: Steden]"
        assert "L.control.layers" in m.to_html()

    def test_plain_map_has_no_layer_control(self, tmp_path: Path) -> None:
        """
        Scenario: A map without groups, names or a choice of basemaps.

        Given: A single unnamed layer
        When: The map is built
        Then: No layer control is added
        """
        assert "L.control.layers" not in _html(self.POINT, root=tmp_path)

    def test_layer_control_can_be_forced_off(self, tmp_path: Path) -> None:
        """
        Scenario: The layer control is switched off although the map has groups.

        Given: A grouped layer and layer_control set to false
        When: The map is built
        Then: No layer control is added
        """
        assert "L.control.layers" not in _html({**self.POINT, "group": "Steden"}, root=tmp_path, layer_control=False)

    def test_legend_title_and_view(self, tmp_path: Path) -> None:
        """
        Scenario: A map has a title, a legend, a centre and extra controls.

        Given: A specification with a title, a legend entry, a centre with zoom and a fullscreen button
        When: The map is built
        Then: The title and the legend label are in the map, and no note is raised
        """
        m, _, notes = build_map(
            _spec(
                self.POINT,
                title="Meetpunten",
                legend={"title": "Status", "entries": [{"color": "#27ae60", "label": "Gereed"}]},
                center={"lat": 52.37, "lon": 4.9},
                zoom=14,
                fullscreen=True,
            ),
            tmp_path,
        )

        html = m.get_standalone_html()
        assert "Meetpunten" in html
        assert "Gereed" in html
        assert '"zoom": 14' in html
        assert notes == []

    def test_zoom_without_center_is_noted(self, tmp_path: Path) -> None:
        """
        Scenario: A zoom level is given without a centre.

        Given: A specification with zoom and no center
        When: The map is built
        Then: A note says the zoom was ignored
        """
        _, _, notes = build_map(_spec(self.POINT, zoom=14), tmp_path)

        assert notes == ["'zoom' was ignored: without a 'center' the map fits its data."]

    def test_carto_basemap_without_key_is_noted(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, recwarn: pytest.WarningsRecorder) -> None:
        """
        Scenario: A CARTO basemap is chosen and the server has no API key.

        Given: No CARTO API key in the environment
        When: A map with two basemaps, one of them CARTO, is built
        Then: A note names the environment variable, no warning escapes, and the choice of basemaps gets a layer control
        """
        monkeypatch.delenv(CARTO_API_KEY_ENV, raising=False)

        m, _, notes = build_map(_spec(self.POINT, basemap=["openstreetmap", "cartodb_positron"]), tmp_path)

        assert CARTO_API_KEY_ENV in notes[0]
        assert len(recwarn) == 0
        assert "L.control.layers" in m.to_html()

    def test_carto_basemap_with_key(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Scenario: A CARTO basemap is chosen and the server has an API key.

        Given: A CARTO API key in the environment
        When: A map on a CARTO basemap is built
        Then: The key is in the tile URL and no note is raised
        """
        monkeypatch.setenv(CARTO_API_KEY_ENV, "secret-key")

        m, _, notes = build_map(_spec(self.POINT, basemap="cartodb_dark"), tmp_path)

        assert "?key=secret-key" in m.to_html()
        assert notes == []


class TestRendering:
    """Scenarios for writing the map to the working directory."""

    SPEC: dict[str, Any] = {"type": "markers", "points": [{"x": 4.9, "y": 52.37, "caption": "Amsterdam"}]}  # noqa: RUF012

    def test_html_is_written_into_the_working_directory(self, tmp_path: Path) -> None:
        """
        Scenario: A map is rendered to a nested path without a suffix.

        Given: An output path in a folder that does not exist yet, without .html
        When: The map is rendered
        Then: The folder is created and the file gets the .html suffix
        """
        result = render_map(_spec(self.SPEC, output="maps/steden"), tmp_path)

        assert result.html_path == tmp_path.resolve() / "maps" / "steden.html"
        assert result.extent == (4.9, 52.37, 4.9, 52.37)
        assert "Amsterdam" in result.html_path.read_text(encoding="utf-8")
        assert result.png_path is None

    def test_existing_map_is_overwritten(self, tmp_path: Path) -> None:
        """
        Scenario: A map is rendered twice to the same file.

        Given: A map that was already rendered to map.html
        When: Another map is rendered to the same file
        Then: The file holds the second map
        """
        render_map(_spec(self.SPEC), tmp_path)

        result = render_map(_spec({"type": "markers", "points": [{"x": 5.12, "y": 52.09, "caption": "Utrecht"}]}), tmp_path)

        assert "Utrecht" in result.html_path.read_text(encoding="utf-8")

    def test_file_that_is_not_a_map_is_not_overwritten(self, tmp_path: Path) -> None:
        """
        Scenario: The output would replace a page that is not a map.

        Given: An index.html that has nothing to do with maps
        When: A map is rendered to index.html
        Then: A MapSpecError is raised and the file is unchanged
        """
        (tmp_path / "index.html").write_text("<h1>My Leaflet tutorial</h1>", encoding="utf-8")

        with pytest.raises(MapSpecError, match="was not made by this server"):
            render_map(_spec(self.SPEC, output="index.html"), tmp_path)
        assert (tmp_path / "index.html").read_text(encoding="utf-8") == "<h1>My Leaflet tutorial</h1>"

    def test_suffixless_output_cannot_reach_a_symlink_out_of_the_working_directory(self, tmp_path: Path) -> None:
        """
        Scenario: The output has no suffix and the file it becomes is a symlink to a map elsewhere.

        Given: A map outside the working directory and report.html inside it linking to that map
        When: A map is rendered to 'report'
        Then: A MapSpecError is raised and the outside map is unchanged
        """
        root = tmp_path / "root"
        root.mkdir()
        outside = render_map(_spec(self.SPEC, output="outside"), tmp_path).html_path
        before = outside.read_text(encoding="utf-8")
        (root / "report.html").symlink_to(outside)

        with pytest.raises(MapSpecError, match="outside the working directory"):
            render_map(_spec(self.SPEC, output="report"), root)
        assert outside.read_text(encoding="utf-8") == before

    @pytest.mark.parametrize(("output", "message"), [("map.png", "must be an .html file"), ("../map.html", "outside the working directory")])
    def test_bad_output_is_refused(self, tmp_path: Path, output: str, message: str) -> None:
        """
        Scenario: The output is not an HTML file inside the working directory.

        Given: An output with another suffix, or outside the working directory
        When: The map is rendered
        Then: A MapSpecError explains what is wrong
        """
        with pytest.raises(MapSpecError, match=message):
            render_map(_spec(self.SPEC, output=output), tmp_path)

    def test_png_is_written_next_to_the_html(self, tmp_path: Path) -> None:
        """
        Scenario: A PNG is asked for and the browser is available.

        Given: An export that writes PNG bytes
        When: The map is rendered with png set to true
        Then: The PNG sits next to the HTML and its bytes are returned
        """
        with patch.object(Map, "to_image", return_value=_png()):
            result = render_map(_spec(self.SPEC, png=True), tmp_path)

        assert result.png_path == tmp_path.resolve() / "map.png"
        assert result.png_bytes is not None
        assert _png_chunks(result.png_bytes) == [(b"IHDR", _IHDR), (b"IDAT", _IDAT), (b"tEXt", b"Software\x00mapyta-mcp"), (b"IEND", b"")]
        assert result.png_path.read_bytes() == result.png_bytes

    def test_a_leftover_temporary_file_is_not_written_through(self, tmp_path: Path) -> None:
        """
        Scenario: The folder holds a link with the name of a temporary file, pointing outside the working directory.

        Given: A link named like the temporary file of the map, to a file elsewhere
        When: The map is rendered
        Then: The map is written and the file elsewhere is untouched
        """
        root = tmp_path / "project"
        root.mkdir()
        outside = tmp_path / "elsewhere.txt"
        outside.write_text("keep me", encoding="utf-8")
        (root / ".map.html.tmp").symlink_to(outside)

        result = render_map(_spec(self.SPEC), root)

        assert result.html_path.is_file()
        assert outside.read_text(encoding="utf-8") == "keep me"
        assert sorted(path.name for path in root.iterdir()) == [".map.html.tmp", "map.html"]

    def test_png_of_a_regenerated_map_is_replaced(self, tmp_path: Path) -> None:
        """
        Scenario: A map with a PNG is rendered a second time.

        Given: A map and its PNG, both made by an earlier render
        When: The map is rendered again with png set to true
        Then: The PNG is replaced
        """
        with patch.object(Map, "to_image", side_effect=[_png(b"first"), _png(b"second")]):
            render_map(_spec(self.SPEC, png=True), tmp_path)
            result = render_map(_spec(self.SPEC, png=True), tmp_path)

        assert result.png_bytes is not None
        assert result.png_path is not None
        assert _png_chunks(result.png_path.read_bytes())[1] == (b"IDAT", zlib.compress(b"second"))
        assert result.notes == []

    def test_existing_image_is_not_overwritten(self, tmp_path: Path) -> None:
        """
        Scenario: A PNG is asked for where the user already has an image of that name.

        Given: A map.png that is the user's own and no map.html yet
        When: A map is rendered with png set to true
        Then: The HTML is written, the image is untouched and a note says why there is no PNG
        """
        (tmp_path / "map.png").write_bytes(b"holiday photo")

        with patch.object(Map, "to_image") as to_image:
            result = render_map(_spec(self.SPEC, png=True), tmp_path)

        to_image.assert_not_called()
        assert result.html_path.is_file()
        assert (tmp_path / "map.png").read_bytes() == b"holiday photo"
        assert "No PNG was made: 'map.png' exists and was not made by this server" in result.notes[0]

    def test_existing_image_survives_a_second_render(self, tmp_path: Path) -> None:
        """
        Scenario: The user's image is still there when the same map is rendered again.

        Given: A map.png that is the user's own, and a map.html made by an earlier render
        When: The map is rendered again with png set to true
        Then: The image is still untouched
        """
        (tmp_path / "map.png").write_bytes(b"holiday photo")
        render_map(_spec(self.SPEC), tmp_path)

        with patch.object(Map, "to_image") as to_image:
            result = render_map(_spec(self.SPEC, png=True), tmp_path)

        to_image.assert_not_called()
        assert (tmp_path / "map.png").read_bytes() == b"holiday photo"
        assert "No PNG was made" in result.notes[0]

    def test_failed_write_keeps_the_previous_map(self, tmp_path: Path) -> None:
        """
        Scenario: Writing the map fails halfway, for instance on a full disk.

        Given: A map made by an earlier render
        When: The next render fails while writing
        Then: The previous map is intact, no temporary file is left, and a later render succeeds
        """
        first = render_map(_spec(self.SPEC, title="Eerste"), tmp_path).html_path.read_text(encoding="utf-8")

        with patch.object(Path, "replace", side_effect=OSError("No space left on device")), pytest.raises(OSError, match="No space left"):
            render_map(_spec(self.SPEC, title="Tweede"), tmp_path)

        assert (tmp_path / "map.html").read_text(encoding="utf-8") == first
        assert [path.name for path in tmp_path.iterdir()] == ["map.html"]
        assert "Tweede" in render_map(_spec(self.SPEC, title="Tweede"), tmp_path).html_path.read_text(encoding="utf-8")

    def test_png_cannot_reach_a_symlink_out_of_the_working_directory(self, tmp_path: Path) -> None:
        """
        Scenario: The PNG next to the map is a symlink to a file elsewhere.

        Given: A working directory where map.png links to a file outside it
        When: A map is rendered with png set to true
        Then: Nothing is written through the link and a note says why there is no PNG
        """
        root = tmp_path / "root"
        root.mkdir()
        outside = tmp_path / "outside.png"
        outside.write_bytes(b"elsewhere")
        (root / "map.png").symlink_to(outside)

        with patch.object(Map, "to_image") as to_image:
            result = render_map(_spec(self.SPEC, png=True), root)

        to_image.assert_not_called()
        assert outside.read_bytes() == b"elsewhere"
        assert "outside the working directory" in result.notes[0]

    @pytest.mark.parametrize(
        ("error", "expected"), [(ImportError("Image export requires selenium>=4.6.\n  pip install"), "selenium"), (RuntimeError(), "RuntimeError")]
    )
    def test_png_failure_keeps_the_html(self, tmp_path: Path, error: Exception, expected: str) -> None:
        """
        Scenario: A PNG is asked for and cannot be made.

        Given: An export that fails, with or without a message
        When: The map is rendered with png set to true
        Then: The HTML is written and a one-line note says why there is no PNG
        """
        with patch.object(Map, "to_image", side_effect=error):
            result = render_map(_spec(self.SPEC, png=True), tmp_path)

        assert result.html_path.is_file()
        assert result.png_bytes is None
        assert result.notes[0].startswith("No PNG was made:")
        assert expected in result.notes[0]
        assert "\n" not in result.notes[0]
