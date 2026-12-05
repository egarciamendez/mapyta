# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Run all tests
uv run pytest

# Run a single test file
uv run pytest tests/test_map_creation.py

# Run a single test by name
uv run pytest tests/test_map_creation.py -k "test_name"

# Lint
uv run ruff check .

# Format
uv run ruff format .

# Type check
uv run ty check

# Docs preview (live reload)
uv run --group docs zensical serve

# Docs production build (the way CI does it)
uv run --group docs zensical build --clean --strict

# Run the executable docs examples against the recorded PDOK/CBS responses
uv run pytest tests/test_docs_examples.py

# Re-record the PDOK/CBS responses used by the tutorial examples
MAPYTA_DOCS_REFRESH=1 uv run pytest tests/test_docs_examples.py --no-cov

# Rebuild the GeoJSON files in docs/_data from their open-data sources (all, or the named datasets)
uv run --group docs python scripts/build_docs_data.py
uv run --group docs python scripts/build_docs_data.py cpts monuments
```

## Architecture

`mapyta` is a high-level interactive map builder wrapping [Folium](https://python-visualization.github.io/folium/) (
which wraps Leaflet.js). The public API is a single `Map` class; everything else is internal.

### Module responsibilities

| Module           | Role                                                                                                                                                               |
|------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `map.py`         | `Map` class — the entire public API for building and exporting maps                                                                                                |
| `config.py`      | Dataclasses for configuration: `MapConfig`, `StrokeStyle`, `FillStyle`, `CircleStyle`, `HeatmapStyle`, `PopupStyle`, `TooltipStyle`                                |
| `coordinates.py` | CRS detection and transformation to WGS84 via `pyproj`; auto-detects Dutch RD New (EPSG:28992) from coordinate ranges                                              |
| `markers.py`     | Builds Folium `DivIcon` markers from emoji, text, or plain strings                                                                                                 |
| `tiles.py`       | `TILE_PROVIDERS` dict mapping shorthand keys (e.g. `"cartodb_positron"`, `"kadaster_brt"`) to tile URLs and attributions                                           |
| `geojson.py`     | Loads GeoJSON from dicts, file paths, or strings                                                                                                                   |
| `markdown.py`    | Converts Markdown to HTML for tooltips/popups; `RawHTML` wrapper bypasses conversion                                                                               |
| `style.py`       | `resolve_style()` helper that coerces `dict                                                                                                                        | dataclass | None` to a typed dataclass |
| `export.py`      | PNG/SVG export via headless Chrome (Selenium); guarded by `check_selenium()` which raises `ImportError` if the `export` optional dependency group is not installed |

### Documentation site

The site is built with [Zensical](https://zensical.org) from `zensical.toml`; the nav lives there too. The API reference pages are generated
from the docstrings by the built-in `api-autonav` plugin, and the `redirects` plugin keeps the old API reference URLs working.
`tests/test_docs_config.py` checks that every nav page exists, every page is in the nav, and every redirect target exists.

Zensical does not run MkDocs hooks. Code blocks with `exec="true"` are executed by markdown-exec during the build, which renders an exception as
the block's output instead of failing. `tests/test_docs_examples.py` runs every such block, so a broken example fails the test suite.

### Documentation network fixtures

The examples in `docs/tutorial/open-data.md` call PDOK and CBS. During a docs build those calls go to the live services. In
`tests/test_docs_examples.py` they replay the responses recorded in `docs/_fixtures/`, and a request without a recording fails the test, so the
test suite never depends on an upstream service being reachable or stable.

The weekly `docs-upstream-check` workflow re-records against the live services and fails when a response changed — that is the
signal to refresh the fixtures and update the affected example.

### Documentation example data

The examples show real places. Coordinates typed out in an example were looked up in Dutch open data (PDOK Locatieserver, BAG, CBS, TOP10NL), so
do not invent or estimate a coordinate for a named place: look it up. Examples that need more data than fits in a code block download a GeoJSON
file from `docs/_data/` through its raw GitHub URL on `main`. `scripts/build_docs_data.py` builds those files from their sources (BRO, RCE, CBS,
ProRail, TOP10NL, BAG); `docs/tutorial/index.md` lists the sources for readers.

Those downloads are recorded in `docs/_fixtures/` like the PDOK and CBS calls. A new or changed data file only exists at its raw URL once it is
on `main`, so on the branch that adds it, write its fixture from the local file instead of recording it. The docs preview build points the
examples at the pull request's own commit for the same reason.

The examples write files such as `m.to_html("provincies.html")`. The tests run them in a temporary directory; a docs build writes them to the
repository root, where `.gitignore` keeps them out of git.

### Key design patterns

- **Fluent chaining**: all `add_*` and configuration methods return `Self`.
- **Feature groups**: `create_feature_group(name)` targets subsequent `add_*` calls to a named Folium `FeatureGroup`;
  `reset_target()` returns to the base map.
- **CRS transparency**: geometries in any CRS are passed directly; `coordinates.py` handles transformation. Explicit
  override via `source_crs` on `Map.__init__` or per call.
- **Optional Selenium**: image export is behind the `export` optional dependency (`pip install mapyta[export]`). The
  guard in `export.py` provides a clear install message on `ImportError`.

### Commits and branches

- Commit as the repository owner, Enrique García, using the name and e-mail of his own commits in `git log`. Never commit as Claude or any other tool.
- A commit message is a single line in conventional-commit form (`docs: ...`, `fix: ...`). No body.
- Never mention Claude or any AI tool in a commit: no `Co-Authored-By` trailer, no session link, no "generated with" line.
- Name a branch so a person can read what it is for: `<type>/<short-description>`, such as `docs/real-example-data`. No generated names, no
  random suffixes, and never Claude or any AI tool in the name.
- Keep pull request descriptions short and to the point.

### Style conventions

- Docstrings follow NumPy convention (enforced by ruff `pydocstyle`).
- Line length: 150 characters.
- Quote style: double quotes.
- `T20` (no `print`) is enforced everywhere except `docs/`.
