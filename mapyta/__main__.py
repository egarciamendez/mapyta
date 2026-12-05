"""Command line of Mapyta: ``python -m mapyta agents`` and ``python -m mapyta mcp``."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from mapyta import agents


def main(argv: Sequence[str] | None = None) -> None:
    """Run the Mapyta command line.

    Parameters
    ----------
    argv : Sequence[str] | None
        Command-line arguments. ``None`` reads them from ``sys.argv``.
    """
    parser = argparse.ArgumentParser(prog="python -m mapyta", description="Mapyta command line.")
    commands = parser.add_subparsers(dest="command", required=True)

    guide = commands.add_parser("agents", help="Print the instructions that teach an AI coding agent how to use Mapyta.")
    guide.add_argument("--format", choices=["markdown", "skill"], default="markdown", help="'skill' wraps the guide as an Agent Skill (SKILL.md).")
    guide.add_argument("--output", type=Path, default=None, help="Write to this file instead of standard output.")

    commands.add_parser("mcp", help="Run the Mapyta MCP server over stdio (needs the 'mcp' extra).", add_help=False)

    args, rest = parser.parse_known_args(argv)
    if args.command == "mcp":
        from mapyta.mcp import main as mcp_main  # noqa: PLC0415

        mcp_main(rest)
        return
    if rest:
        parser.error(f"unrecognized arguments: {' '.join(rest)}")

    text = agents.render(args.format)
    if args.output is None:
        sys.stdout.write(text)
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")


if __name__ == "__main__":  # pragma: no cover
    main()
