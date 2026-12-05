"""BDD-style tests for the agent guide that ships with the package, and the command line that prints it."""

import re
from pathlib import Path
from unittest.mock import patch

import pytest

import mapyta
from mapyta import agents
from mapyta.__main__ import main
from mapyta.style import PALETTES
from mapyta.tiles import TILE_PROVIDERS

ROOT = Path(__file__).parents[1]
PYTHON_BLOCK = re.compile(r"```python\n(.*?)```", re.DOTALL)
GUIDE_BLOCKS = PYTHON_BLOCK.findall(agents.guide())


class TestGuide:
    """Scenarios for the guide staying true to the package it describes."""

    @pytest.mark.parametrize("code", GUIDE_BLOCKS, ids=[f"block-{index}" for index in range(len(GUIDE_BLOCKS))])
    def test_every_example_runs(self, code: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Scenario: An agent copies an example from the guide.

        Given: A Python block from the guide
        When: It is run in an empty directory
        Then: It runs without errors and writes the map it says it writes
        """
        monkeypatch.chdir(tmp_path)

        exec(compile(code, "agent_guide.md", "exec"), {"__name__": "__guide__"})

        outputs = re.findall(r'to_html\("([^"]+)"\)', code)
        assert all((tmp_path / name).is_file() for name in outputs)

    def test_guide_has_examples(self) -> None:
        """
        Scenario: The guide is more than prose.

        Given: The guide
        When: Its Python blocks are collected
        Then: There are several
        """
        assert len(GUIDE_BLOCKS) >= 5

    def test_every_method_the_guide_names_exists(self) -> None:
        """
        Scenario: The guide names a method that was renamed or removed.

        Given: Every method-like name in the guide's inline code
        When: It is looked up on Map
        Then: It exists
        """
        names = set(re.findall(r"`(?:m\.|Map\.|await )?((?:add|to|create|set|reset|enable|from)_[a-z_]+)\(", agents.guide()))

        assert len(names) > 20
        assert sorted(name for name in names if not hasattr(mapyta.Map, name)) == []

    def test_every_basemap_and_palette_the_guide_names_exists(self) -> None:
        """
        Scenario: The guide names a basemap or palette that does not exist.

        Given: The basemap and palette paragraphs of the guide
        When: Their names are compared with the package
        Then: The basemaps are all tile providers and the palettes are exactly the built-in ones
        """
        text = agents.guide()
        basemaps = re.search(r"Basemaps without an account: (.*?)\. The", text, re.DOTALL)
        palettes = re.search(r"Palettes for `colors=`: (.*?), or a", text, re.DOTALL)
        assert basemaps is not None
        assert palettes is not None

        assert set(re.findall(r"`(\w+)`", basemaps[1])) <= set(TILE_PROVIDERS)
        assert set(re.findall(r"`(\w+)`", palettes[1])) == set(PALETTES)

    def test_repository_skill_matches_the_package(self) -> None:
        """
        Scenario: The guide changed and the skill in the repository was not regenerated.

        Given: skills/mapyta/SKILL.md in the repository
        When: It is compared with the skill the package renders
        Then: They are identical
        """
        committed = (ROOT / "skills" / "mapyta" / "SKILL.md").read_text(encoding="utf-8")

        assert committed == agents.skill(), "Regenerate with: uv run python -m mapyta agents --format skill --output skills/mapyta/SKILL.md"

    def test_skill_has_front_matter(self) -> None:
        """
        Scenario: An agent loads the guide as a skill.

        Given: The guide rendered as a skill
        When: Its front matter is read
        Then: It names the skill and describes when to use it, each on a single line, followed by the guide
        """
        front_matter, body = agents.skill().removeprefix("---\n").split("\n---\n\n", 1)

        name, description = front_matter.split("\n")
        assert name == "name: mapyta"
        assert description.startswith("description: Build interactive maps")
        assert ": " not in description.removeprefix("description: ")
        assert body == agents.guide()


class TestCommandLine:
    """Scenarios for ``python -m mapyta``."""

    def test_agents_prints_the_guide(self, capsys: pytest.CaptureFixture[str]) -> None:
        """
        Scenario: An agent asks the installed package for its guide.

        Given: The package
        When: python -m mapyta agents is run
        Then: The guide is printed
        """
        main(["agents"])

        assert capsys.readouterr().out == agents.guide()

    def test_agents_writes_the_skill_to_a_file(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """
        Scenario: A user installs the guide as a skill.

        Given: An output path in a folder that does not exist yet
        When: python -m mapyta agents --format skill --output is run
        Then: The skill is written there and nothing is printed
        """
        target = tmp_path / "skills" / "mapyta" / "SKILL.md"

        main(["agents", "--format", "skill", "--output", str(target)])

        assert target.read_text(encoding="utf-8") == agents.skill()
        assert capsys.readouterr().out == ""

    def test_agents_rejects_unknown_arguments(self, capsys: pytest.CaptureFixture[str]) -> None:
        """
        Scenario: The command is given an option it does not have.

        Given: An unknown option
        When: python -m mapyta agents is run with it
        Then: It exits and names the option
        """
        with pytest.raises(SystemExit):
            main(["agents", "--bogus"])

        assert "unrecognized arguments: --bogus" in capsys.readouterr().err

    def test_mcp_starts_the_server_with_the_remaining_arguments(self) -> None:
        """
        Scenario: The MCP server is started through python -m mapyta.

        Given: The package
        When: python -m mapyta mcp --root is run
        Then: The arguments after mcp are passed on to the server
        """
        with patch("mapyta.mcp.main") as mcp_main:
            main(["mcp", "--root", "data"])

        mcp_main.assert_called_once_with(["--root", "data"])
