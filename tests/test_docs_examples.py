"""Run every executable code block in the documentation, so a broken example fails the test suite.

markdown-exec renders an exception raised inside a code block as the block's output, and the docs build still succeeds. These tests are where a
broken example is caught.

The open-data tutorial calls PDOK and CBS. Here those calls replay responses recorded under ``docs/_fixtures``, so the tests never touch the network
and a request without a recording fails. Set ``MAPYTA_DOCS_REFRESH=1`` to record them again from the live services; the weekly
``docs-upstream-check`` workflow does that and fails when a response changed.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import textwrap
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
import requests

if TYPE_CHECKING:
    from collections.abc import Mapping

    from requests import Response, Session

DOCS_DIR = Path(__file__).parents[1] / "docs"
FIXTURE_DIR = DOCS_DIR / "_fixtures"
INDEX_FILE = FIXTURE_DIR / "index.json"
REFRESH = os.environ.get("MAPYTA_DOCS_REFRESH") == "1"

EXEC_BLOCK = re.compile(
    r"^(?P<indent>[ \t]*)```python (?P<options>[^\n]*exec=\"true\"[^\n]*)\n(?P<code>.*?)^(?P=indent)```",
    re.MULTILINE | re.DOTALL,
)
# Any fence that markdown-exec would execute, in whatever language, fence style or truthy value
ANY_EXEC_FENCE = re.compile(r"^[ \t]*(?:`{3,}|~{3,})[^\n]*\bexec=\"?(?P<value>[^\"\s]*)\"?[^\n]*$", re.MULTILINE)
SUPPORTED_EXEC_FENCE = re.compile(r"^[ \t]*```python [^\n]*exec=\"true\"")
DISABLED_EXEC_VALUES = {"off", "false", "no", "0"}


def _pages_with_code_blocks() -> list[Path]:
    return sorted(page for page in DOCS_DIR.rglob("*.md") if EXEC_BLOCK.search(page.read_text(encoding="utf-8")))


def _fingerprint(method: str, url: str, params: Mapping[str, str]) -> str:
    """Build the cache key a request is stored under in ``docs/_fixtures``.

    Parameters
    ----------
    method
        HTTP method, upper-cased.
    url
        Request URL without the query string.
    params
        Query parameters as strings; empty when there are none.

    Returns
    -------
    str
        Hex digest identifying this request.
    """
    payload = json.dumps([method, url, sorted(params.items())], sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def _replay(fixture: Path) -> Response:
    """Rebuild a response from a recorded fixture.

    Parameters
    ----------
    fixture
        Path to the gzipped JSON fixture.

    Returns
    -------
    Response
        A response carrying the recorded status, headers, URL and body.
    """
    stored = json.loads(gzip.decompress(fixture.read_bytes()).decode("utf-8"))
    response = requests.models.Response()
    response.status_code = stored["status_code"]
    response._content = stored["body"].encode("utf-8")  # noqa: SLF001
    response.headers.update(stored["headers"])
    response.url = stored["url"]
    response.encoding = "utf-8"
    return response


def _record(fixture: Path, response: Response, method: str, key: str) -> None:
    """Store a live response and list it in the fixture index.

    Parameters
    ----------
    fixture
        Path the fixture is written to.
    response
        The live response to store.
    method
        HTTP method, upper-cased.
    key
        Cache key of the request.
    """
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "status_code": response.status_code,
        "headers": {"Content-Type": response.headers.get("Content-Type", "")},
        "url": response.url,
        "body": response.text,
    }
    # mtime=0 keeps the file byte-identical when the response is, so an unchanged upstream gives no diff
    fixture.write_bytes(gzip.compress(json.dumps(payload).encode("utf-8"), 9, mtime=0))

    index = json.loads(INDEX_FILE.read_text(encoding="utf-8")) if INDEX_FILE.exists() else {}
    index[key] = f"{method} {response.url}"
    INDEX_FILE.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n", encoding="utf-8")


@pytest.fixture
def recorded_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Serve every ``requests`` call from ``docs/_fixtures``, or record it when ``MAPYTA_DOCS_REFRESH=1``."""
    original = requests.sessions.Session.request

    def request(self: Session, method: str, url: str, **kwargs: Any) -> Response:  # noqa: ANN401
        raw_params = kwargs.get("params")
        params = {str(name): str(value) for name, value in raw_params.items()} if isinstance(raw_params, dict) else {}
        upper = method.upper()
        key = _fingerprint(upper, url, params)
        fixture = FIXTURE_DIR / f"{key}.json.gz"

        if not REFRESH:
            if not fixture.exists():
                pytest.fail(f"No recorded response for {upper} {url} (key {key}). Record it with MAPYTA_DOCS_REFRESH=1.")
            return _replay(fixture)

        response = original(self, method, url, **kwargs)
        response.raise_for_status()
        _record(fixture, response, upper, key)
        return response

    monkeypatch.setattr(requests.sessions.Session, "request", request)


def test_every_executable_code_block_is_tested() -> None:
    """Test that every code block markdown-exec runs uses the form these tests recognise, so none is skipped silently."""
    unrecognised = []
    for page in sorted(DOCS_DIR.rglob("*.md")):
        text = page.read_text(encoding="utf-8")
        for fence in ANY_EXEC_FENCE.finditer(text):
            if fence["value"].lower() in DISABLED_EXEC_VALUES or SUPPORTED_EXEC_FENCE.match(fence.group(0)):
                continue
            line = text.count("\n", 0, fence.start()) + 1
            unrecognised.append(f"{page.relative_to(DOCS_DIR).as_posix()}:{line}: {fence.group(0).strip()}")

    assert not unrecognised, (
        'These code blocks are executed by markdown-exec but not by these tests. Write them as ```python exec="true" '
        "or extend EXEC_BLOCK in this file:\n" + "\n".join(unrecognised)
    )


@pytest.mark.usefixtures("recorded_network")
@pytest.mark.parametrize("page", _pages_with_code_blocks(), ids=lambda page: page.relative_to(DOCS_DIR).as_posix())
def test_code_blocks_run_without_errors(page: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """Test that all code blocks on a page run, each in its own namespace as markdown-exec runs them."""
    monkeypatch.chdir(tmp_path)  # the examples write files such as map.html

    for number, block in enumerate(EXEC_BLOCK.finditer(page.read_text(encoding="utf-8")), start=1):
        code = compile(textwrap.dedent(block["code"]), f"{page.name}, code block {number}", "exec")
        exec(code, {"__name__": "__main__"})

    capsys.readouterr()  # the examples print whole maps; keep them out of a failure report
