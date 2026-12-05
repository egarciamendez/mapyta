# AGENTS.md

Guidance for AI coding agents that work on the code in this repository. `CLAUDE.md` imports this file, so there is one source.

Looking for how to *use* Mapyta from an agent? That is `python -m mapyta agents`, or the "AI agents" section of the documentation.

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
uv run python scripts/build_llms_txt.py site

# Regenerate the Agent Skill after changing mapyta/agent_guide.md
uv run python -m mapyta agents --format skill --output skills/mapyta/SKILL.md

# Run the MCP server locally
uv run mapyta-mcp --root .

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
which wraps Leaflet.js). The public API is the `Map` class, the configuration dataclasses in `config.py` and the names re-exported from `__init__.py`; everything else is
internal. Around it sit two ways for AI agents to use
the library: a guide that ships in the package, and an MCP server.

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
| `export.py`      | PNG export via headless Chrome (Selenium); guarded by `check_selenium()` which raises `ImportError` if the `export` optional dependency group is not installed |
| `agents.py`      | Renders the agent guide (`agent_guide.md`, shipped in the wheel) as Markdown or as an Agent Skill                                                                  |
| `__main__.py`    | `python -m mapyta agents` prints that guide; `python -m mapyta mcp` starts the MCP server                                                                          |
| `mcp/spec.py`    | Pydantic models of the declarative map specification, the input of the `create_map` MCP tool                                                                       |
| `mcp/builder.py` | Turns a specification into a `Map` and writes it; reads data files; confines all file access to the working directory. Knows nothing about MCP                     |
| `mcp/server.py`  | The MCP server (`mapyta-mcp`): three tools over stdio. Guarded by `check_mcp()`, which raises `ImportError` if the `mcp` optional dependency group is missing      |

### Documentation site

The site is built with [Zensical](https://zensical.org) from `zensical.toml`; the nav lives there too. The API reference pages are generated
from the docstrings by the built-in `api-autonav` plugin, and the `redirects` plugin keeps the old API reference URLs working.
`tests/test_docs_config.py` checks that every nav page exists, every page is in the nav, and every redirect target exists.

Zensical does not run MkDocs hooks. Code blocks with `exec="true"` are executed by markdown-exec during the build, which renders an exception as
the block's output instead of failing. `tests/test_docs_examples.py` runs every such block, so a broken example fails the test suite.

### AI agents

Everything an agent reads about using Mapyta comes from one file, `mapyta/agent_guide.md`. From it are derived: the output of
`python -m mapyta agents`, the skill in `skills/mapyta/SKILL.md` (committed, and checked against the package by `tests/test_agents.py`),
the "Agent guide" page of the site (a snippet include), and the opening of `llms-full.txt`. Edit the guide, regenerate the skill, done.
`tests/test_agents.py` runs every Python block in the guide and checks that every method, basemap and palette it names exists, so update
the guide when the public API changes.

`scripts/build_llms_txt.py` runs after `zensical build` in the docs workflows and writes `llms.txt`, `llms-full.txt` and a Markdown copy
of every page into `site/`.

The MCP server takes one declarative specification per map (`mapyta/mcp/spec.py`) rather than mirroring the `Map` API method by method. The fields of
`MapSpec` are the arguments of the `create_map` tool.
Keep it that way: a new capability is a new field or layer type on the specification, handled in `mcp/builder.py`. The field descriptions
are what the agent sees, and the reference tables on the "MCP server" page are generated from them. A specification that cannot be built
raises `MapSpecError` with a message written for the agent, because the server passes it on verbatim. Tests drive the server through an
in-process MCP client (`tests/test_mcp_server.py`).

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
- **Optional MCP**: the MCP server is behind the `mcp` optional dependency (`pip install mapyta[mcp]`), which also brings Pydantic.
  Nothing outside `mapyta/mcp/` may import either, and `mapyta/mcp/__init__.py` itself imports neither.

### Style conventions

- Docstrings follow NumPy convention (enforced by ruff `pydocstyle`).
- Line length: 150 characters.
- Quote style: double quotes.
- `T20` (no `print`) is enforced everywhere except `docs/`.
