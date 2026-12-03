"""BDD-style tests for the built-in tile providers and the CARTO API key."""
# ruff: noqa: SLF001

import folium
import pytest

from mapyta import Map, MapConfig
from mapyta.tiles import CARTO_PROVIDERS, TILE_PROVIDERS


def _tile_urls(m: Map) -> list[str]:
    return [child.tiles for child in m._map._children.values() if isinstance(child, folium.TileLayer)]


class TestDefaultTiles:
    """Scenarios for the default base map."""

    def test_default_base_map_is_openstreetmap(self) -> None:
        """
        Scenario: A map without a tile_layer uses OpenStreetMap.

        Given: A MapConfig with default settings
        When: A Map is built
        Then: Its only tile layer is OpenStreetMap, which needs no API key
        """
        # Arrange - Given
        config = MapConfig()

        # Act - When
        m = Map(config=config)

        # Assert - Then
        assert config.tile_layer == "openstreetmap"
        assert _tile_urls(m) == ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"]


class TestCartoApiKey:
    """Scenarios for the CARTO providers, which need an API key."""

    @pytest.mark.parametrize("key", sorted(CARTO_PROVIDERS))
    def test_api_key_is_added_to_carto_tiles(self, key: str) -> None:
        """
        Scenario: A CARTO API key is appended to the CARTO tile URL.

        Given: A MapConfig with a CARTO tile layer and carto_api_key
        When: A Map is built
        Then: The tile URL carries the key as a query parameter
        """
        # Arrange - Given
        config = MapConfig(tile_layer=key, carto_api_key="my-key")

        # Act - When
        m = Map(config=config)

        # Assert - Then
        assert _tile_urls(m) == [f"{TILE_PROVIDERS[key]['tiles']}?key=my-key"]

    def test_carto_without_key_warns(self) -> None:
        """
        Scenario: A CARTO tile layer without an API key warns about the watermark.

        Given: A MapConfig with cartodb_positron and no carto_api_key
        When: A Map is built
        Then: A UserWarning points at the missing key, and the tiles are still added
        """
        # Arrange - Given
        config = MapConfig(tile_layer="cartodb_positron")

        # Act - When
        with pytest.warns(UserWarning, match="CARTO API key"):
            m = Map(config=config)

        # Assert - Then
        assert _tile_urls(m) == [TILE_PROVIDERS["cartodb_positron"]["tiles"]]

    def test_carto_layer_added_later_uses_key(self) -> None:
        """
        Scenario: add_tile_layer with a CARTO provider uses the configured key.

        Given: A map with carto_api_key and the default base map
        When: cartodb_dark is added with add_tile_layer
        Then: The added layer's URL carries the key
        """
        # Arrange - Given
        m = Map(config=MapConfig(carto_api_key="my-key"))

        # Act - When
        m.add_tile_layer("cartodb_dark")

        # Assert - Then
        assert _tile_urls(m)[-1] == f"{TILE_PROVIDERS['cartodb_dark']['tiles']}?key=my-key"

    @pytest.mark.parametrize(
        "tile_layer",
        ["esri_gray", "openstreetmap", "https://tiles.example.com/{z}/{x}/{y}.png"],
    )
    def test_key_stays_off_other_tile_urls(self, tile_layer: str) -> None:
        """
        Scenario: The CARTO key never reaches a non-CARTO provider or a custom tile host.

        Given: A MapConfig with carto_api_key and a non-CARTO tile layer
        When: A Map is built
        Then: The tile URL does not carry the key
        """
        # Arrange - Given
        config = MapConfig(tile_layer=tile_layer, carto_api_key="my-key", attribution="Example tiles")

        # Act - When
        m = Map(config=config)

        # Assert - Then
        (url,) = _tile_urls(m)
        assert "my-key" not in url
        if tile_layer.startswith("https://"):
            assert url == tile_layer

    def test_explicit_tiles_url_is_used_as_given(self) -> None:
        """
        Scenario: add_tile_layer with an explicit tiles URL does not add the CARTO key.

        Given: A map with carto_api_key
        When: A layer is added with its own tiles URL
        Then: That URL is used unchanged
        """
        # Arrange - Given
        m = Map(config=MapConfig(carto_api_key="my-key"))
        url = "https://tiles.example.com/{z}/{x}/{y}.png"

        # Act - When
        m.add_tile_layer("Custom", tiles=url, attribution="Example tiles")

        # Assert - Then
        assert _tile_urls(m)[-1] == url
