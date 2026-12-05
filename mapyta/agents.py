"""Instructions that teach an AI coding agent how to use Mapyta.

The guide ships inside the package, so what an agent reads always describes the installed version. ``python -m mapyta agents`` prints it, and
``python -m mapyta agents --format skill`` wraps it as an Agent Skill (a ``SKILL.md`` file).
"""

from importlib import resources
from typing import Literal

GuideFormat = Literal["markdown", "skill"]
"""Output formats of :func:`render`."""

SKILL_NAME = "mapyta"

SKILL_DESCRIPTION = (
    "Build interactive maps in Python with Mapyta. Covers markers, lines, polygons, choropleths, heatmaps and layer toggles from Shapely geometries, "
    "GeoJSON or (Geo)DataFrames, exported to standalone HTML or PNG. Use when the user asks for a map, wants to plot coordinates or geodata, "
    "mentions Mapyta, or works with Dutch RD New (EPSG 28992) coordinates."
)
"""When an agent should load the skill. Kept free of ``: `` so it stays a plain YAML scalar."""


def guide() -> str:
    """Return the agent guide as Markdown.

    Returns
    -------
    str
        The guide for the installed version of Mapyta.
    """
    return resources.files("mapyta").joinpath("agent_guide.md").read_text(encoding="utf-8")


def skill() -> str:
    """Return the agent guide as an Agent Skill.

    Returns
    -------
    str
        The content of a ``SKILL.md`` file: YAML front matter with the skill's name and description, followed by the guide.
    """
    return f"---\nname: {SKILL_NAME}\ndescription: {SKILL_DESCRIPTION}\n---\n\n{guide()}"


def render(fmt: GuideFormat = "markdown") -> str:
    """Return the agent guide in the given format.

    Parameters
    ----------
    fmt : GuideFormat
        ``"markdown"`` for the plain guide, ``"skill"`` for a ``SKILL.md`` file.

    Returns
    -------
    str
        The rendered guide.
    """
    return skill() if fmt == "skill" else guide()
