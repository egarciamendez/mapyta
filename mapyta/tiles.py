"""Tile provider definitions for Mapyta."""

import warnings
from typing import Literal

TileProviderKey = Literal[
    "openstreetmap",
    "cartodb_positron",
    "cartodb_dark",
    "esri_satellite",
    "esri_topo",
    "stamen_terrain",
    "stamen_toner",
    "kadaster_brt",
    "kadaster_luchtfoto",
    "kadaster_grijs",
    "cartodb_voyager",
    "esri_streets",
    "esri_gray",
    "esri_ocean",
    "opentopomap",
    "stamen_watercolor",
    "stadia_alidade",
    "stadia_dark",
]
"""Valid built-in tile provider keys for :class:`~mapyta.config.MapConfig`."""

TILE_PROVIDERS: dict[str, dict[str, str]] = {
    "openstreetmap": {"tiles": "OpenStreetMap", "attr": "OpenStreetMap", "name": "OpenStreetMap"},
    "cartodb_positron": {
        "tiles": "https://basemaps.cartocdn.com/rastertiles/light_all/{z}/{x}/{y}{r}.png",
        "attr": "&copy; OpenStreetMap contributors &copy; CARTO",
        "name": "CartoDB Positron",
    },
    "cartodb_dark": {
        "tiles": "https://basemaps.cartocdn.com/rastertiles/dark_all/{z}/{x}/{y}{r}.png",
        "attr": "&copy; OpenStreetMap contributors &copy; CARTO",
        "name": "CartoDB Dark",
    },
    "esri_satellite": {
        "tiles": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        "attr": "Esri World Imagery",
        "name": "Esri Satellite",
    },
    "esri_topo": {
        "tiles": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
        "attr": "Esri World Topo Map",
        "name": "Esri Topo",
    },
    "stamen_terrain": {
        "tiles": "https://tiles.stadiamaps.com/tiles/stamen_terrain/{z}/{x}/{y}{r}.png",
        "attr": "Stadia/Stamen Terrain",
        "name": "Stamen Terrain",
    },
    "stamen_toner": {
        "tiles": "https://tiles.stadiamaps.com/tiles/stamen_toner/{z}/{x}/{y}{r}.png",
        "attr": "Stadia/Stamen Toner",
        "name": "Stamen Toner",
    },
    "kadaster_brt": {
        "tiles": "https://service.pdok.nl/brt/achtergrondkaart/wmts/v2_0/standaard/EPSG:3857/{z}/{x}/{y}.png",
        "attr": "Kadaster BRT Achtergrondkaart",
        "name": "Kadaster BRT",
    },
    "kadaster_luchtfoto": {
        "tiles": "https://service.pdok.nl/hwh/luchtfotorgb/wmts/v1_0/Actueel_orthoHR/EPSG:3857/{z}/{x}/{y}.png",
        "attr": "Kadaster Luchtfoto",
        "name": "Kadaster Luchtfoto",
    },
    "kadaster_grijs": {
        "tiles": "https://service.pdok.nl/brt/achtergrondkaart/wmts/v2_0/grijs/EPSG:3857/{z}/{x}/{y}.png",
        "attr": "Kadaster BRT Grijs",
        "name": "Kadaster Grijs",
    },
    # --- Additional providers ---
    "cartodb_voyager": {
        "tiles": "https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
        "attr": "&copy; OpenStreetMap contributors &copy; CARTO",
        "name": "CartoDB Voyager",
    },
    "esri_streets": {
        "tiles": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        "attr": "Esri World Street Map",
        "name": "Esri Streets",
    },
    "esri_gray": {
        "tiles": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        "attr": "Esri Light Gray Canvas",
        "name": "Esri Gray",
    },
    "esri_ocean": {
        "tiles": "https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}",
        "attr": "Esri World Ocean Base",
        "name": "Esri Ocean",
    },
    "opentopomap": {
        "tiles": "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
        "attr": "&copy; OpenStreetMap contributors, SRTM | &copy; OpenTopoMap (CC-BY-SA)",
        "name": "OpenTopoMap",
    },
    "stamen_watercolor": {
        "tiles": "https://tiles.stadiamaps.com/tiles/stamen_watercolor/{z}/{x}/{y}.jpg",
        "attr": "Stadia/Stamen Watercolor",
        "name": "Stamen Watercolor",
    },
    "stadia_alidade": {
        "tiles": "https://tiles.stadiamaps.com/tiles/alidade_smooth/{z}/{x}/{y}{r}.png",
        "attr": "&copy; Stadia Maps &copy; OpenMapTiles &copy; OpenStreetMap contributors",
        "name": "Stadia Alidade Smooth",
    },
    "stadia_dark": {
        "tiles": "https://tiles.stadiamaps.com/tiles/alidade_smooth_dark/{z}/{x}/{y}{r}.png",
        "attr": "&copy; Stadia Maps &copy; OpenMapTiles &copy; OpenStreetMap contributors",
        "name": "Stadia Alidade Dark",
    },
}

#: Providers served by CARTO, which shows an "API key required" watermark on every tile requested without a key.
CARTO_PROVIDERS = frozenset({"cartodb_positron", "cartodb_dark", "cartodb_voyager"})


def resolve_provider(key: str, carto_api_key: str | None = None, stacklevel: int = 2) -> dict[str, str] | None:
    """Look up a built-in tile provider, adding the CARTO API key to CARTO tile URLs.

    Parameters
    ----------
    key : str
        Provider key, case-insensitive (e.g. ``"cartodb_positron"``).
    carto_api_key : str | None
        CARTO basemaps API key, appended as ``?key=...`` to CARTO tile URLs.
        Without one, CARTO serves a watermark and a warning is emitted.
    stacklevel : int
        Stack level of that warning, counted from the caller of this function, so it can point at the user's code.

    Returns
    -------
    dict[str, str] | None
        A copy of the provider entry, or ``None`` when ``key`` is not a built-in provider.
    """
    provider = TILE_PROVIDERS.get(key.lower())
    if provider is None:
        return None
    provider = dict(provider)
    if key.lower() in CARTO_PROVIDERS:
        if carto_api_key:
            provider["tiles"] = f"{provider['tiles']}?key={carto_api_key}"
        else:
            warnings.warn(
                f"The {key!r} tiles show an 'API key required' watermark without a CARTO API key. "
                "Get a free key at https://carto.com/basemaps/apikey and pass it as MapConfig(carto_api_key=...), "
                "or choose another tile_layer.",
                UserWarning,
                stacklevel=stacklevel + 1,
            )
    return provider
