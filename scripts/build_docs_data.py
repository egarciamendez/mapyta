"""Rebuild the GeoJSON files in ``docs/_data`` that the documentation examples load.

The examples that need more data than fits in a code block read a small GeoJSON file from this repository. Every file is derived from a Dutch
open-data service; this script is the recipe, so a file can be traced back to its source and refreshed.

Run it from the repository root, for everything or for the named datasets only::

    uv run --group docs python scripts/build_docs_data.py
    uv run --group docs python scripts/build_docs_data.py cpts monuments

After a rebuild, re-record the responses the tests replay with ``MAPYTA_DOCS_REFRESH=1 uv run pytest tests/test_docs_examples.py --no-cov``
once the new files are on the ``main`` branch.
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import re
import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

import requests
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, box, mapping, shape
from shapely.ops import transform, unary_union

DATA_DIR = Path(__file__).parents[1] / "docs" / "_data"

CBS_DISTRICTS = "https://service.pdok.nl/cbs/wijkenbuurten/2024/wfs/v1_0"
BRO_CPT = "https://publiek.broservices.nl/sr/cpt/v1/characteristics/searches"
RCE_MONUMENTS = "https://data.geo.cultureelerfgoed.nl/openbaar/wfs"
PRORAIL = "https://service.pdok.nl/prorail/spoorwegen/wfs/v1_0"
BAG = "https://service.pdok.nl/lv/bag/wfs/v2_0"
TOP10NL_ROADS = "https://api.pdok.nl/brt/top10nl/ogc/v1/collections/wegdeel_hartlijn/items"
RD_NEW = "http://www.opengis.net/def/crs/EPSG/0/28992"

# Utrecht city centre, in RD New (EPSG:28992) and in WGS84
CENTRE_RD = "135900,455000,137500,456800,EPSG:28992"
CENTRE_WGS84 = {"lowerCorner": {"lat": 52.080, "lon": 5.100}, "upperCorner": {"lat": 52.100, "lon": 5.140}}

INTERCITY_STOPS = ["Amsterdam Centraal", "Utrecht Centraal", "'s-Hertogenbosch", "Eindhoven Centraal"]
URBANITY = {1: "Very strongly urban", 2: "Strongly urban", 3: "Moderately urban", 4: "Hardly urban", 5: "Not urban"}

TO_RD = Transformer.from_crs(4326, 28992, always_xy=True)
TO_WGS84 = Transformer.from_crs(28992, 4326, always_xy=True)

Feature = dict[str, Any]
Node = tuple[float, float]


def _get(url: str, params: dict[str, Any] | None = None, body: dict[str, Any] | None = None) -> requests.Response:
    """Request a URL, retrying while the service answers with an error.

    Parameters
    ----------
    url
        Address to request.
    params
        Query parameters.
    body
        JSON body; when given the request is a POST.

    Returns
    -------
    requests.Response
        The successful response.
    """
    for attempt in range(8):
        response = requests.request("POST" if body else "GET", url, params=params, json=body, timeout=120)
        if response.ok:
            return response
        time.sleep(2 + 2 * attempt)
    response.raise_for_status()
    return response


def _wfs(url: str, type_name: str, *, bbox: str | None = None, equals: tuple[str, str] | None = None, srs: str = "EPSG:4326") -> list[Feature]:
    """Read every feature of a WFS layer, page by page.

    Parameters
    ----------
    url
        WFS endpoint.
    type_name
        Layer to read.
    bbox
        Bounding box as ``minx,miny,maxx,maxy,crs``.
    equals
        Property name and the value it must equal.
    srs
        Coordinate reference system of the returned geometries.

    Returns
    -------
    list[Feature]
        The GeoJSON features.
    """
    params: dict[str, Any] = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": type_name}
    params |= {"outputFormat": "application/json", "srsName": srs, "count": 1000}
    if bbox:
        params["bbox"] = bbox
    if equals:
        name, value = equals
        comparison = f"<PropertyIsEqualTo><ValueReference>{name}</ValueReference><Literal>{value}</Literal></PropertyIsEqualTo>"
        params["filter"] = f'<Filter xmlns="http://www.opengis.net/fes/2.0">{comparison}</Filter>'

    features: list[Feature] = []
    while True:
        page = _get(url, params | {"startIndex": len(features)}).json()["features"]
        features += page
        if len(page) < params["count"]:
            return features


def _ogc_items(url: str, bbox: str) -> list[Feature]:
    """Read every feature of an OGC API collection inside a WGS84 bounding box, with the geometries in RD New."""
    features: list[Feature] = []
    params: dict[str, Any] | None = {"f": "json", "limit": 1000, "bbox": bbox, "crs": RD_NEW}
    while True:
        page = _get(url, params).json()
        features += page["features"]
        following = [link["href"] for link in page["links"] if link["rel"] == "next"]
        if not following:
            return features
        url, params = following[0], None


def _to_rd(geometry: shapely.Geometry) -> shapely.Geometry:
    return transform(lambda x, y, z=None: TO_RD.transform(x, y), geometry)  # noqa: ARG005


def _to_wgs84(geometry: shapely.Geometry) -> shapely.Geometry:
    """Reproject from RD New to WGS84, rounded to five decimals (about a metre)."""
    return shapely.set_precision(transform(lambda x, y, z=None: TO_WGS84.transform(x, y), geometry), 0.00001)  # noqa: ARG005


def _feature(geometry: shapely.Geometry, **properties: Any) -> Feature:  # noqa: ANN401
    return {"type": "Feature", "properties": properties, "geometry": mapping(geometry)}


def _write(name: str, features: list[Feature]) -> None:
    """Write a feature collection to ``docs/_data``, one feature per line so a refresh gives a readable diff."""
    lines = ",\n".join(json.dumps(feature, ensure_ascii=False, separators=(",", ":")) for feature in features)
    path = DATA_DIR / f"{name}.geojson"
    path.write_text(f'{{"type":"FeatureCollection","features":[\n{lines}\n]}}\n', encoding="utf-8")
    print(f"{path.relative_to(DATA_DIR.parents[1])}: {len(features)} features, {path.stat().st_size / 1024:.0f} kB")


def _utrecht_districts() -> list[Feature]:
    return _wfs(CBS_DISTRICTS, "wijkenbuurten:wijken", equals=("gemeentenaam", "Utrecht"))


def districts() -> None:
    """Build ``utrecht-districts``: the ten districts (wijken) of Utrecht with their 2024 population, from CBS Wijken en Buurten."""
    source = sorted(_utrecht_districts(), key=lambda feature: feature["properties"]["wijkcode"])
    # Simplify as one coverage, so neighbouring districts keep sharing their border
    outlines = shapely.coverage_simplify([_to_rd(shape(feature["geometry"])) for feature in source], tolerance=10)
    features = []
    for feature, outline in zip(source, outlines, strict=True):
        properties = feature["properties"]
        features.append(
            _feature(
                _to_wgs84(outline),
                code=properties["wijkcode"],
                name=re.sub(r"^Wijk \d+ ", "", properties["wijknaam"]),
                population=properties["aantalInwoners"],
                density=properties["bevolkingsdichtheidInwonersPerKm2"],
                urbanity=URBANITY[properties["stedelijkheidAdressenPerKm2"]],
            )
        )
    _write("utrecht-districts", features)


def _tag(document: str, name: str) -> str:
    match = re.search(rf"<(?:\w+:)?{name}[^>]*>([^<]*)<", document)
    return match.group(1) if match else ""


def cpts() -> None:
    """Build ``utrecht-cpts``: the cone penetration tests in the centre of Utrecht, from the BRO (Basisregistratie Ondergrond)."""
    today = datetime.now(tz=UTC).date().isoformat()
    search = {"registrationPeriod": {"beginDate": "2015-01-01", "endDate": today}, "area": {"boundingBox": CENTRE_WGS84}}
    documents = re.findall(r"<dispatchDocument>(.*?)</dispatchDocument>", _get(BRO_CPT, body=search).text, re.DOTALL)

    features = []
    for document in sorted(documents, key=lambda document: _tag(document, "broId")):
        if _tag(document, "deregistered") != "nee":
            continue
        location = re.search(r"standardizedLocation.*?<gml:pos>([\d.]+) ([\d.]+)", document, re.DOTALL)
        if location is None:
            continue
        point = shapely.Point(round(float(location.group(2)), 5), round(float(location.group(1)), 5))
        features.append(
            _feature(
                point,
                bro_id=_tag(document, "broId"),
                date=_tag(document, "startTime"),
                final_depth=round(float(_tag(document, "finalDepth")), 1),
                quality_class=_tag(document, "qualityClass"),
            )
        )
    _write("utrecht-cpts", features)


def monuments() -> None:
    """Build ``utrecht-monuments``: the national monuments in the centre of Utrecht, from the Rijksdienst voor het Cultureel Erfgoed."""
    source = _wfs(RCE_MONUMENTS, "openbaar:rijksmonumentpunten", bbox=CENTRE_RD)
    features = []
    for feature in sorted(source, key=lambda feature: feature["properties"]["rijksmonument_nummer"]):
        properties = feature["properties"]
        features.append(
            _feature(
                shape(feature["geometry"]),
                number=properties["rijksmonument_nummer"],
                category=properties["hoofdcategorie"],
                # The register suffixes some types with a one-letter code, as in "Woonhuis(K)"
                type=re.sub(r"\s*\([A-Z]\)\s*$", "", properties["subcategorie"] or "").strip(),
            )
        )
    _write("utrecht-monuments", features)


def _line_graph(lines: list[Feature], snap: float = 0) -> dict[Node, list[tuple[Node, float]]]:
    """Turn centre lines in RD New into a graph, joining vertices of different lines that lie within ``snap`` metres."""
    graph: dict[Node, list[tuple[Node, float]]] = defaultdict(list)
    for feature in lines:
        geometry = feature["geometry"]
        for line in [geometry["coordinates"]] if geometry["type"] == "LineString" else geometry["coordinates"]:
            nodes = [(round(x, 1), round(y, 1)) for x, y, *_ in line]
            for start, end in pairwise(nodes):
                graph[start].append((end, math.dist(start, end)))
                graph[end].append((start, math.dist(start, end)))
    if not snap:
        return graph

    cells: dict[tuple[int, int], list[Node]] = defaultdict(list)
    for node in graph:
        cells[int(node[0] // snap), int(node[1] // snap)].append(node)
    for node in list(graph):
        column, row = int(node[0] // snap), int(node[1] // snap)
        nearby = [other for dx in (-1, 0, 1) for dy in (-1, 0, 1) for other in cells[column + dx, row + dy]]
        # A jump between lines costs three times its length, so the route only jumps where the lines really meet
        graph[node] += [(other, 3 * math.dist(node, other)) for other in nearby if other != node and math.dist(node, other) <= snap]
    return graph


def _shortest_path(graph: dict[Node, list[tuple[Node, float]]], start: Node, end: Node) -> list[Node]:
    distances = {start: 0.0}
    previous: dict[Node, Node] = {}
    queue = [(0.0, start)]
    while queue:
        distance, node = heapq.heappop(queue)
        if node == end:
            break
        if distance > distances[node]:
            continue
        for neighbour, length in graph[node]:
            if distance + length < distances.get(neighbour, math.inf):
                distances[neighbour] = distance + length
                previous[neighbour] = node
                heapq.heappush(queue, (distance + length, neighbour))

    path = [end]
    while path[-1] != start:
        path.append(previous[path[-1]])
    return path[::-1]


def intercity() -> None:
    """Build ``intercity-amsterdam-eindhoven``: the railway from Amsterdam to Eindhoven via Utrecht, from the ProRail track register."""
    corridor = "115000,380000,165000,490000,EPSG:28992"
    graph = _line_graph(_wfs(PRORAIL, "spoorwegen:trace", bbox=corridor, srs="EPSG:28992"), snap=80)
    stations = {feature["properties"]["naam"]: feature for feature in _wfs(PRORAIL, "spoorwegen:station", srs="EPSG:28992")}

    stops = []
    for name in INTERCITY_STOPS:
        x, y, *_ = stations[name]["geometry"]["coordinates"]
        stops.append(min(graph, key=lambda node, x=x, y=y: math.dist(node, (x, y))))
    route: list[Node] = [stops[0]]
    for start, end in pairwise(stops):
        route += _shortest_path(graph, start, end)[1:]

    line = LineString(route).simplify(15)
    _write("intercity-amsterdam-eindhoven", [_feature(_to_wgs84(line), name="Amsterdam Centraal to Eindhoven Centraal", stations=INTERCITY_STOPS)])


def commute() -> None:
    """Build ``utrecht-bike-commute``: a ride from Utrecht Centraal to the Science Park over the TOP10NL road network.

    The route is real; the timestamps are not a recording. They place a rider at a steady 18 km/h along it, one position every 30 seconds.
    """
    roads = [road for road in _ogc_items(TOP10NL_ROADS, "5.100,52.078,5.185,52.100") if road["properties"]["typeweg"] != "autosnelweg"]
    graph = _line_graph(roads)
    station, campus = TO_RD.transform(5.11106, 52.09005), TO_RD.transform(5.17545, 52.08518)
    start, end = (min(graph, key=lambda node, place=place: math.dist(node, place)) for place in (station, campus))
    route = LineString(_shortest_path(graph, start, end))

    metres_per_step = 18 / 3.6 * 30
    steps = math.ceil(route.length / metres_per_step)
    positions = _to_wgs84(LineString([route.interpolate(min(step * metres_per_step, route.length)) for step in range(steps + 1)]))
    departure = datetime(2024, 6, 3, 8, 0, tzinfo=UTC)
    times = [(departure + timedelta(seconds=30 * step)).strftime("%Y-%m-%dT%H:%M:%S") for step in range(steps + 1)]
    properties = {
        "times": times,
        "style": {"color": "#e67e22", "weight": 4},
        "icon": "circle",
        "iconstyle": {"fillColor": "#e67e22", "fillOpacity": 1, "stroke": True, "radius": 6, "color": "#fff", "weight": 2},
        "popup": "Utrecht Centraal to Utrecht Science Park",
    }
    _write("utrecht-bike-commute", [_feature(positions, **properties)])


def buildings() -> None:
    """Build ``utrecht-buildings``: one in every 60 buildings of Utrecht with its year of construction, from the BAG."""
    municipality = unary_union([_to_rd(shape(feature["geometry"])) for feature in _utrecht_districts()])
    min_x, min_y, max_x, max_y = (int(value // 1000) * 1000 for value in municipality.bounds)

    found: dict[str, tuple[shapely.Point, int]] = {}
    # The BAG holds well over a hundred thousand buildings here; read them a square kilometre at a time
    for x in range(min_x, max_x + 1000, 1000):
        for y in range(min_y, max_y + 1000, 1000):
            if not municipality.intersects(box(x, y, x + 1000, y + 1000)):
                continue
            for feature in _wfs(BAG, "bag:pand", bbox=f"{x},{y},{x + 1000},{y + 1000},EPSG:28992", srs="EPSG:28992"):
                properties = feature["properties"]
                centre = shape(feature["geometry"]).centroid
                year = int(properties["bouwjaar"] or 0)
                if properties["status"] == "Pand in gebruik" and 1000 < year <= datetime.now(tz=UTC).year and municipality.contains(centre):
                    found[properties["identificatie"]] = (centre, year)

    sample = [found[identifier] for identifier in sorted(found)][::60]
    _write("utrecht-buildings", [_feature(_to_wgs84(centre), year=year) for centre, year in sample])


DATASETS = {
    "districts": districts,
    "cpts": cpts,
    "monuments": monuments,
    "intercity": intercity,
    "commute": commute,
    "buildings": buildings,
}


def main() -> None:
    """Rebuild the datasets named on the command line, or all of them."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("datasets", nargs="*", choices=[*DATASETS, []], help="datasets to rebuild; all when omitted")
    arguments = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for name in arguments.datasets or DATASETS:
        DATASETS[name]()


if __name__ == "__main__":
    main()
