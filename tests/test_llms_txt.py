"""Tests for ``scripts/build_llms_txt.py``, which publishes the documentation as Markdown for AI agents."""

from __future__ import annotations

import importlib.util
import tomllib
from pathlib import Path
from types import ModuleType

import pytest

from mapyta import agents

ROOT = Path(__file__).parents[1]
CONFIG = tomllib.loads((ROOT / "zensical.toml").read_text(encoding="utf-8"))["project"]


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("build_llms_txt", ROOT / "scripts" / "build_llms_txt.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCRIPT = _load_script()


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A site directory holding only what the script writes."""
    site_dir = tmp_path_factory.mktemp("site")
    SCRIPT.build(site_dir)
    return site_dir


def test_clean_markdown_strips_what_only_the_site_generator_understands() -> None:
    """Test that front matter, fence options and hidden lines are removed, and nested fences keep their indentation."""
    page = (
        "---\nhide:\n  - navigation\n---\n\n# Title\n\n"
        '```python exec="true" html="true"\nm = 1\nprint(m)  # markdown-exec: hide\n```\n\n'
        '    ```python title="x"\n    n = 2\n    ```\n'
    )

    assert SCRIPT.clean_markdown(page) == "# Title\n\n```python\nm = 1\n```\n\n    ```python\n    n = 2\n    ```\n"


def test_clean_markdown_writes_out_included_files() -> None:
    """Test that a page which includes the packaged guide is published with the guide itself."""
    assert SCRIPT.clean_markdown('--8<-- "mapyta/agent_guide.md"\n') == agents.guide()


def test_clean_markdown_replaces_an_output_only_block_by_its_output() -> None:
    """Test that a block which shows only its output is published as that output, while a block that shows its source stays code."""
    page = '# T\n\n```python exec="true"\nprint("| a | b |")\n```\n\n```python exec="true" source="above"\nprint("kept")\n```\n'

    assert SCRIPT.clean_markdown(page) == '# T\n\n| a | b |\n\n```python\nprint("kept")\n```\n'


def test_mcp_page_is_published_with_its_reference_tables(site: Path) -> None:
    """Test that the Markdown copy of the MCP server page holds the generated specification tables, not their generator."""
    text = (site / "agents" / "mcp.md").read_text(encoding="utf-8")

    assert "#### Layer `choropleth`" in text
    assert "| `value_column` *(required)* |" in text
    assert "def table(" not in text


def test_site_url_can_be_overridden(tmp_path: Path) -> None:
    """Test that a pull request preview gets links to itself rather than to the production site."""
    SCRIPT.build(tmp_path, site_url="https://example.org/pr-preview/pr-1")

    text = (tmp_path / "llms.txt").read_text(encoding="utf-8")
    assert "(https://example.org/pr-preview/pr-1/tutorial/first-map.md)" in text
    assert CONFIG["site_url"] not in text


def test_nav_pages_flattens_sections() -> None:
    """Test that nested nav entries come out in order, with their section and title."""
    nav = [{"Home": "index.md"}, {"Guide": ["guide/index.md", {"First": "guide/first.md"}]}]

    assert SCRIPT.nav_pages(nav) == [("Home", "Home", "index.md"), ("Guide", "", "guide/index.md"), ("Guide", "First", "guide/first.md")]


def test_page_title_falls_back_when_there_is_no_heading() -> None:
    """Test that the title is the first level-one heading, or the fallback."""
    assert SCRIPT.page_title("intro\n\n# Real title\n", "x.md") == "Real title"
    assert SCRIPT.page_title("no heading here", "x.md") == "x.md"


def test_llms_txt_links_every_page_as_markdown(site: Path) -> None:
    """Test that llms.txt starts with the title and summary, and that every link to the site has a file behind it."""
    text = (site / "llms.txt").read_text(encoding="utf-8")
    site_url = CONFIG["site_url"]

    assert text.startswith(f"# Mapyta\n\n> {SCRIPT.SUMMARY}\n")
    links = [link.removeprefix(site_url) for link in SCRIPT.re.findall(r"\]\(([^)]+)\)", text)]
    pages = [link for link in links if link.endswith((".md", ".txt"))]
    assert len(pages) > 20
    assert all((site / page).is_file() for page in pages)
    assert "## Tutorial" in text
    assert "## AI agents" in text


def test_llms_full_txt_is_the_guide_and_the_tutorial(site: Path) -> None:
    """Test that llms-full.txt opens with the agent guide, holds the tutorial, and has no site-generator syntax left."""
    text = (site / "llms-full.txt").read_text(encoding="utf-8")

    assert text.startswith(agents.guide())
    assert "# Your First Map" in text
    assert "# FAQ" in text
    assert 'exec="true"' not in text
    assert "markdown-exec: hide" not in text


def test_generated_pages_are_left_out(site: Path) -> None:
    """Test that the generated API reference and the landing page are linked or skipped, not copied."""
    assert not (site / "index.md").exists()
    assert not (site / CONFIG["plugins"]["api-autonav"]["api_root_uri"]).exists()


def test_absolute_links_rebases_relative_links_outside_code() -> None:
    """Test that a relative link points at its page on the site, while absolute links, anchors and code are left alone."""
    page = "See [first](first-map.md#intro), [up](../agents/mcp.md), [site](https://example.org/x) and [here](#top).\n```python\na[0](b.md)\n```"

    result = SCRIPT.absolute_links(page, "tutorial/index.md", "https://docs.example/mapyta/")

    assert "[first](https://docs.example/mapyta/tutorial/first-map.md#intro)" in result
    assert "[up](https://docs.example/mapyta/agents/mcp.md)" in result
    assert "[site](https://example.org/x)" in result
    assert "[here](#top)" in result
    assert "a[0](b.md)" in result


def test_absolute_links_leaves_inline_code_alone() -> None:
    """Test that link syntax shown as inline code is not rewritten, while a real link on the same line is."""
    line = "Write `[links](url)` or ``[a](b.md)``, see [formatting](text.md)."

    result = SCRIPT.absolute_links(line, "tutorial/geometries.md", "https://docs.example/mapyta/")

    assert result == "Write `[links](url)` or ``[a](b.md)``, see [formatting](https://docs.example/mapyta/tutorial/text.md)."


def test_llms_full_txt_has_no_relative_links(site: Path) -> None:
    """Test that the links of the tutorial pages still resolve from the combined file."""
    text = (site / "llms-full.txt").read_text(encoding="utf-8")

    assert f"]({CONFIG['site_url'].rstrip('/')}/tutorial/first-map.md)" in text
    assert "](first-map.md)" not in text
