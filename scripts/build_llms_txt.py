"""Write ``llms.txt``, ``llms-full.txt`` and a Markdown copy of every tutorial page into the built documentation site.

Zensical renders the pages to HTML only, and an AI agent reads Markdown far more cheaply than HTML. Run this after ``zensical build``::

    uv run python scripts/build_llms_txt.py site [--site-url https://...]

``llms.txt`` follows https://llmstxt.org: a summary and a link per page. ``llms-full.txt`` is the agent guide followed by every tutorial page,
for an agent that wants the documentation in a single request.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import re
import tomllib
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

ROOT = Path(__file__).parents[1]
DOCS_DIR = ROOT / "docs"
GUIDE_PAGE = "agents/guide.md"

SUMMARY = (
    "Mapyta is a Python library that builds interactive maps (Leaflet, through Folium) from Shapely geometries, GeoJSON and (Geo)DataFrames. "
    "The whole public API is one class, `Map`; a map is exported as a standalone HTML file or a PNG."
)

FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n+", re.DOTALL)
FENCE_OPTIONS = re.compile(r"^(?P<fence>[ \t]*```\w+)[ \t]+\S.*$", re.MULTILINE)
HIDDEN_LINE = re.compile(r"^.*# markdown-exec: hide[ \t]*\n", re.MULTILINE)
# A block that is executed and shows only its output, as the generated reference tables on the MCP server page are
OUTPUT_ONLY_BLOCK = re.compile(r'^```python exec="true"\n(?P<code>.*?)^```\n', re.MULTILINE | re.DOTALL)
RELATIVE_LINK = re.compile(r"\]\((?![a-z][a-z0-9+.-]*:|#|/)([^)\s]+)\)")
INLINE_CODE = re.compile(r"(`+)(?:(?!\1).)+\1")
SNIPPET = re.compile(r'^--8<-- "(?P<path>[^"]+)"[ \t]*$', re.MULTILINE)


def clean_markdown(text: str) -> str:
    """Strip what only the site generator understands from a documentation page.

    Parameters
    ----------
    text : str
        The page source.

    Returns
    -------
    str
        The page without front matter, without the options on code fences, without the lines markdown-exec hides from the reader, with
        the files it includes from the repository written out, and with each block that only shows its output replaced by that output.
    """
    text = SNIPPET.sub(lambda match: (ROOT / match["path"]).read_text(encoding="utf-8").strip(), text)
    text = OUTPUT_ONLY_BLOCK.sub(lambda match: run_block(match["code"]), text)
    text = FRONT_MATTER.sub("", text)
    text = HIDDEN_LINE.sub("", text)
    return FENCE_OPTIONS.sub(r"\g<fence>", text).strip() + "\n"


def run_block(code: str) -> str:
    """Run a documentation code block and return what it prints, as markdown-exec does during the site build.

    Parameters
    ----------
    code : str
        Python source of the block.

    Returns
    -------
    str
        Everything the block wrote to standard output.
    """
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(compile(code, "<docs>", "exec"), {"__name__": "__docs__"})
    return output.getvalue()


def nav_pages(entries: list[Any], section: str = "") -> list[tuple[str, str, str]]:
    """Flatten the nav of ``zensical.toml``.

    Parameters
    ----------
    entries : list[Any]
        The ``nav`` list, or one of its nested sections.
    section : str
        Title of the section *entries* belongs to; empty at the top level.

    Returns
    -------
    list[tuple[str, str, str]]
        ``(section, title, page)`` per page, in nav order. A page listed without a title gets an empty one.
    """
    pages = []
    for entry in entries:
        if isinstance(entry, str):
            pages.append((section, "", entry))
            continue
        for title, target in entry.items():
            if isinstance(target, list):
                pages.extend(nav_pages(target, title))
            else:
                pages.append((section or title, title, target))
    return pages


def _rebase_line(line: str, base: str) -> str:
    """Make the relative links of one line of Markdown absolute, leaving its inline code as it is."""
    parts, end = [], 0
    for code in [*INLINE_CODE.finditer(line), None]:
        text = line[end : code.start() if code else len(line)]
        parts.append(RELATIVE_LINK.sub(lambda match: f"]({urljoin(base, match.group(1))})", text))
        if code:
            parts.append(code.group())
            end = code.end()
    return "".join(parts)


def absolute_links(text: str, page: str, site_url: str) -> str:
    """Make the relative links of a page absolute, so they still work once the page is part of one combined file.

    Parameters
    ----------
    text : str
        Markdown of the page.
    page : str
        Path of the page within the site, e.g. ``tutorial/index.md``.
    site_url : str
        Address the site is served from, ending in a slash.

    Returns
    -------
    str
        The Markdown with every relative link outside a code block or inline code pointing at its page on the site.
    """
    lines, in_code = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            in_code = not in_code
        lines.append(line if in_code else _rebase_line(line, site_url + page))
    return "\n".join(lines)


def page_title(text: str, fallback: str) -> str:
    """Return the first level-one heading of a page, or *fallback* when it has none."""
    match = re.search(r"^# (.+)$", text, re.MULTILINE)
    return match.group(1).strip() if match else fallback


def build(site_dir: Path, config: dict[str, Any] | None = None, site_url: str | None = None) -> list[Path]:
    """Write the agent-readable files into a built site.

    Parameters
    ----------
    site_dir : Path
        Output directory of ``zensical build``.
    config : dict[str, Any] | None
        The ``project`` table of ``zensical.toml``. Read from the repository when ``None``.
    site_url : str | None
        Address the site is served from, for the links. Defaults to the ``site_url`` of the configuration; a pull request preview is
        served from elsewhere and passes its own.

    Returns
    -------
    list[Path]
        Every file that was written.
    """
    if config is None:
        config = tomllib.loads((ROOT / "zensical.toml").read_text(encoding="utf-8"))["project"]
    site_url = (site_url or config["site_url"]).rstrip("/") + "/"
    api_root = config["plugins"]["api-autonav"]["api_root_uri"]

    written: list[Path] = []

    def write(relative: str, content: str) -> None:
        target = site_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(target)

    sections: dict[str, list[str]] = {}
    full: list[str] = []
    for section, title, page in nav_pages(config["nav"]):
        if page.startswith(api_root + "/") or page == "index.md":
            continue
        text = clean_markdown((DOCS_DIR / page).read_text(encoding="utf-8"))
        write(page, text)
        if page == GUIDE_PAGE:
            full.insert(0, absolute_links(text, page, site_url))
            continue
        sections.setdefault(section, []).append(f"- [{title or page_title(text, page)}]({site_url}{page})")
        # The showcase repeats the tutorial as one long page, which would only double the size of the full file.
        if section == "Tutorial":
            full.append(absolute_links(text, page, site_url))

    lines = [f"# {config['site_name']}", "", f"> {SUMMARY}", "", "## Start here", ""]
    lines.append(f"- [Mapyta for AI agents]({site_url}{GUIDE_PAGE}): the rules, the API at a glance and tested recipes. Read this first.")
    lines.append(f"- [Full documentation]({site_url}llms-full.txt): the guide and every tutorial page in one file.")
    optional = sections.pop("Showcase", [])
    for section, links in sections.items():
        lines += ["", f"## {section}", "", *links]
    lines += ["", "## Optional", "", *optional, f"- [API reference]({site_url}{api_root.replace(' ', '%20')}/): generated from the docstrings."]

    write("llms.txt", "\n".join(lines) + "\n")
    write("llms-full.txt", "\n\n---\n\n".join(full))
    return written


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("site_dir", type=Path, nargs="?", default=ROOT / "site", help="Output directory of 'zensical build'.")
    parser.add_argument("--site-url", default=None, help="Address the site is served from. Defaults to site_url in zensical.toml.")
    arguments = parser.parse_args()
    for path in build(arguments.site_dir, site_url=arguments.site_url):
        print(path)
