"""Model Context Protocol (MCP) server that lets an AI agent build Mapyta maps.

The server needs the ``mcp`` optional dependency group (``pip install "mapyta[mcp]"``). This module itself imports nothing from it, so
``import mapyta.mcp`` always works; :func:`main` is the entry point of the ``mapyta-mcp`` command and exits with the install command when the
extra is missing.
"""

from collections.abc import Sequence


def check_mcp() -> None:
    """Verify the MCP SDK is available.

    Raises
    ------
    ImportError
        If the ``mcp`` optional dependency group is not installed.
    """
    try:
        import mcp.server.mcpserver  # noqa: PLC0415, F401
    except ImportError:
        raise ImportError(
            "The Mapyta MCP server requires the 'mcp' extra. Install it with:\n  pip install 'mapyta[mcp]'\nor\n  uv add 'mapyta[mcp]'"
        ) from None


def main(argv: Sequence[str] | None = None) -> None:
    """Run the Mapyta MCP server over stdio.

    Parameters
    ----------
    argv : Sequence[str] | None
        Command-line arguments. ``None`` reads them from ``sys.argv``.

    Raises
    ------
    SystemExit
        If the ``mcp`` optional dependency group is not installed; the exit message says how to install it.
    """
    try:
        check_mcp()
    except ImportError as exc:
        raise SystemExit(str(exc)) from None
    from mapyta.mcp.server import run  # noqa: PLC0415

    run(argv)
