"""Check that ``zensical.toml`` and the pages under ``docs/`` agree.

Zensical reports a missing page only when it renders a link to it, so these tests catch a nav entry or redirect that points nowhere, and a page that
was added without being put in the nav.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parents[1]
DOCS_DIR = ROOT / "docs"
CONFIG = tomllib.loads((ROOT / "zensical.toml").read_text(encoding="utf-8"))["project"]
AUTONAV = CONFIG["plugins"]["api-autonav"]


def _nav_pages(entries: list[Any]) -> list[str]:
    pages = []
    for entry in entries:
        targets = entry.values() if isinstance(entry, dict) else [entry]
        for target in targets:
            pages.extend(_nav_pages(target) if isinstance(target, list) else [target])
    return pages


def _generated_api_page(page: str) -> Path | None:
    """Return the module an api-autonav page documents, or ``None`` when the page is not generated."""
    root = AUTONAV["api_root_uri"] + "/"
    if not page.startswith(root):
        return None
    return ROOT / Path(page.removeprefix(root)).with_suffix(".py")


NAV_PAGES = _nav_pages(CONFIG["nav"])
REDIRECTS = CONFIG["plugins"]["redirects"]["redirect_maps"]


def _is_moved_stub(page: Path) -> bool:
    return "(moved)" in page.read_text(encoding="utf-8").splitlines()[0]


@pytest.mark.parametrize("page", NAV_PAGES)
def test_every_nav_page_exists(page: str) -> None:
    """Test that every page in the nav is a file under docs/."""
    assert (DOCS_DIR / page).is_file(), f"{page} is in the nav of zensical.toml but does not exist"


def test_every_page_is_in_the_nav_or_a_moved_stub() -> None:
    """Test that no page is left out of the nav, except a stub that says it moved."""
    pages = {page.relative_to(DOCS_DIR).as_posix() for page in DOCS_DIR.rglob("*.md") if not page.relative_to(DOCS_DIR).parts[0].startswith("_")}
    missing = sorted(page for page in pages - set(NAV_PAGES) if not _is_moved_stub(DOCS_DIR / page))
    assert not missing, f"Pages missing from the nav in zensical.toml: {missing}"


def test_api_reference_covers_the_package() -> None:
    """Test that api-autonav documents a package that exists, in the nav section that holds the overview page."""
    assert all((ROOT / module).is_dir() for module in AUTONAV["modules"])
    title = AUTONAV["nav_section_title"]
    section = next(entry[title] for entry in CONFIG["nav"] if isinstance(entry, dict) and title in entry)
    assert f"{AUTONAV['api_root_uri']}/index.md" in section


@pytest.mark.parametrize(("source", "target"), REDIRECTS.items())
def test_redirect_targets_exist(source: str, target: str) -> None:
    """Test that a redirect leads to a page that exists, and replaces a page that no longer does."""
    generated = _generated_api_page(target)
    assert (DOCS_DIR / target).is_file() or (generated is not None and generated.is_file()), f"{source} redirects to missing {target}"
    assert not (DOCS_DIR / source).exists(), f"{source} is redirected but still exists"
