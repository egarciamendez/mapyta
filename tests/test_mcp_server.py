"""BDD-style tests for the Mapyta MCP server, driven through an in-process MCP client."""

from pathlib import Path
from typing import Any
from unittest.mock import patch

import anyio
import pytest
from mcp.client import Client
from mcp.types import CallToolResult

from mapyta import Map
from mapyta.mcp import check_mcp, main
from mapyta.mcp.server import ROOT_ENV, create_server, run

SPEC: dict[str, Any] = {"layers": [{"type": "markers", "points": [{"x": 4.9, "y": 52.37, "caption": "Amsterdam"}]}]}


def _call(root: Path, tool: str, arguments: dict[str, Any]) -> CallToolResult:
    async def call() -> CallToolResult:
        async with Client(create_server(root)) as client:
            return await client.call_tool(tool, arguments)

    return anyio.run(call)


class TestTools:
    """Scenarios for the tools an agent can call."""

    def test_server_offers_three_documented_tools(self, tmp_path: Path) -> None:
        """
        Scenario: An agent connects and asks what the server can do.

        Given: A running server
        When: The tools are listed
        Then: The three tools are there, each with a description, and create_map documents every layer type
        """

        async def list_tools() -> Any:  # noqa: ANN401
            async with Client(create_server(tmp_path)) as client:
                return (await client.list_tools()).tools

        tools = {tool.name: tool for tool in anyio.run(list_tools)}

        assert sorted(tools) == ["create_map", "inspect_data_file", "list_map_options"]
        assert all(tool.description for tool in tools.values())
        schema = str(tools["create_map"].input_schema)
        assert tools["create_map"].input_schema["required"] == ["layers"]
        assert tools["create_map"].input_schema["properties"]["title"]["description"] == "Title shown at the top of the map."
        assert all(kind in schema for kind in ("markers", "shapes", "geojson", "choropleth", "heatmap", "labels"))

    def test_create_map_writes_html_and_reports_it(self, tmp_path: Path) -> None:
        """
        Scenario: An agent asks for a map.

        Given: A specification with one marker
        When: create_map is called
        Then: The HTML file exists and the reply names it and summarises the layers
        """
        result = _call(tmp_path, "create_map", SPEC)

        html_path = tmp_path.resolve() / "map.html"
        assert not result.is_error
        assert "Amsterdam" in html_path.read_text(encoding="utf-8")
        assert [content.type for content in result.content] == ["text"]
        text = result.content[0].text
        assert f"Map written to {html_path}" in text
        assert "- markers: 1 points" in text
        assert "Extent (WGS84): longitude 4.9000 to 4.9000, latitude 52.3700 to 52.3700" in text
        assert "Notes:" not in text

    def test_create_map_returns_the_png_as_an_image(self, tmp_path: Path) -> None:
        """
        Scenario: An agent asks for a map with a PNG.

        Given: An export that writes PNG bytes
        When: create_map is called with png set to true
        Then: The reply holds the text and the image
        """

        def fake_to_image(_self: Map, path: Path) -> Path:
            path.write_bytes(b"\x89PNG fake")
            return path

        with patch.object(Map, "to_image", fake_to_image):
            result = _call(tmp_path, "create_map", {**SPEC, "png": True})

        assert [content.type for content in result.content] == ["text", "image"]
        assert result.content[1].mime_type == "image/png"
        assert f"PNG written to {tmp_path.resolve() / 'map.png'}" in result.content[0].text

    def test_create_map_reports_notes(self, tmp_path: Path) -> None:
        """
        Scenario: The map is built but something is worth telling.

        Given: A specification with a zoom and no center
        When: create_map is called
        Then: The reply ends with a note
        """
        result = _call(tmp_path, "create_map", {**SPEC, "zoom": 14})

        assert "Notes:\n- 'zoom' was ignored" in result.content[0].text

    def test_create_map_explains_a_specification_it_cannot_build(self, tmp_path: Path) -> None:
        """
        Scenario: The specification names a file that is not there.

        Given: A markers layer reading a missing file
        When: create_map is called
        Then: The reply is an error that carries the reason
        """
        result = _call(tmp_path, "create_map", {"layers": [{"type": "markers", "file": {"path": "nope.csv"}}]})

        assert result.is_error
        assert "File 'nope.csv' not found" in result.content[0].text

    def test_create_map_explains_an_unexpected_failure(self, tmp_path: Path) -> None:
        """
        Scenario: Building the map fails in a way nobody planned for.

        Given: A map that cannot be written
        When: create_map is called
        Then: The reply is an error that names the exception instead of hiding it
        """
        with patch.object(Map, "get_standalone_html", side_effect=OSError("disk full")):
            result = _call(tmp_path, "create_map", SPEC)

        assert result.is_error
        assert "The map could not be built: OSError: disk full" in result.content[0].text

    def test_create_map_rejects_an_invalid_specification(self, tmp_path: Path) -> None:
        """
        Scenario: The specification has a layer type that does not exist.

        Given: A layer of type 'bubbles'
        When: create_map is called
        Then: The reply is an error that lists the layer types
        """
        result = _call(tmp_path, "create_map", {"layers": [{"type": "bubbles"}]})

        assert result.is_error
        assert "'markers'" in result.content[0].text

    def test_inspect_data_file_describes_a_file(self, tmp_path: Path) -> None:
        """
        Scenario: An agent looks at a file before mapping it.

        Given: A CSV with coordinates
        When: inspect_data_file is called
        Then: The reply holds the feature count and the columns
        """
        (tmp_path / "points.csv").write_text("name,x,y\nA,4.9,52.37\n", encoding="utf-8")

        result = _call(tmp_path, "inspect_data_file", {"path": "points.csv"})

        assert result.structured_content["features"] == 1
        assert result.structured_content["columns"] == {"name": "A", "x": 4.9, "y": 52.37}

    def test_inspect_data_file_refuses_a_path_outside_the_working_directory(self, tmp_path: Path) -> None:
        """
        Scenario: An agent asks for a file outside the working directory.

        Given: A path that climbs out of the working directory
        When: inspect_data_file is called
        Then: The reply is an error that says so
        """
        result = _call(tmp_path, "inspect_data_file", {"path": "../secret.csv"})

        assert result.is_error
        assert "outside the working directory" in result.content[0].text

    @pytest.mark.parametrize(
        ("check", "expected"),
        [
            (None, "available"),
            (ImportError("Image export requires selenium>=4.6.\n  pip install"), "unavailable: Image export requires selenium>=4.6."),
        ],
    )
    def test_list_map_options(self, tmp_path: Path, check: Exception | None, expected: str) -> None:
        """
        Scenario: An agent asks which options it has.

        Given: A server with or without a browser for PNG output
        When: list_map_options is called
        Then: The reply lists the basemaps and palettes, the working directory and whether PNG output works
        """
        with patch("mapyta.mcp.server.check_selenium", side_effect=check):
            options = _call(tmp_path, "list_map_options", {}).structured_content

        assert options["working_directory"] == str(tmp_path.resolve())
        assert options["basemaps"]["openstreetmap"] == "OpenStreetMap"
        assert "MAPYTA_CARTO_API_KEY" in options["basemaps"]["cartodb_dark"]
        assert "viridis" in options["palettes"]
        assert options["png"] == expected


class TestCommandLine:
    """Scenarios for starting the server."""

    def test_root_argument_wins(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Scenario: The working directory is given on the command line and in the environment.

        Given: MAPYTA_MCP_ROOT set to one folder and --root to another
        When: The server is started
        Then: It serves over stdio from the folder given with --root
        """
        monkeypatch.setenv(ROOT_ENV, str(tmp_path / "from-env"))

        with patch("mapyta.mcp.server.create_server") as create:
            run(["--root", str(tmp_path)])

        create.assert_called_once_with(tmp_path)
        create.return_value.run.assert_called_once_with("stdio")

    def test_root_from_environment(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Scenario: The working directory is given in the environment only.

        Given: MAPYTA_MCP_ROOT set to a folder
        When: The server is started without arguments
        Then: It serves from that folder
        """
        monkeypatch.setenv(ROOT_ENV, str(tmp_path))

        with patch("mapyta.mcp.server.create_server") as create:
            run([])

        create.assert_called_once_with(tmp_path)

    def test_root_defaults_to_the_current_directory(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Scenario: No working directory is given.

        Given: No --root and no MAPYTA_MCP_ROOT
        When: The server is started through the package entry point
        Then: It serves from the current directory
        """
        monkeypatch.delenv(ROOT_ENV, raising=False)
        monkeypatch.chdir(tmp_path)

        with patch("mapyta.mcp.server.create_server") as create:
            main([])

        create.assert_called_once_with(Path.cwd())

    def test_missing_root_is_an_error(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """
        Scenario: The working directory does not exist.

        Given: A --root that is not a folder
        When: The server is started
        Then: It exits with a message naming the folder
        """
        with pytest.raises(SystemExit):
            run(["--root", str(tmp_path / "missing")])

        assert "does not exist" in capsys.readouterr().err

    def test_missing_extra_is_explained(self) -> None:
        """
        Scenario: The mcp extra is not installed.

        Given: The MCP SDK cannot be imported
        When: check_mcp is called
        Then: An ImportError gives the install command
        """
        with patch.dict("sys.modules", {"mcp.server.mcpserver": None}), pytest.raises(ImportError, match=r"mapyta\[mcp\]"):
            check_mcp()

    def test_command_exits_with_the_install_command_when_the_extra_is_missing(self) -> None:
        """
        Scenario: The mapyta-mcp command is run without the mcp extra.

        Given: The MCP SDK cannot be imported
        When: The command is started
        Then: It exits with the install command instead of a traceback
        """
        with patch.dict("sys.modules", {"mcp.server.mcpserver": None}), pytest.raises(SystemExit, match=r"pip install 'mapyta\[mcp\]'"):
            main([])
