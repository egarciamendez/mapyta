# Mapyta with AI agents

Most maps are now written by asking a coding agent for one. Mapyta ships what such an agent needs, so the first answer is the right one
instead of a guess at the API.

There are two ways to work, and they suit different people:

| You... | Use | What happens |
|--------|-----|--------------|
| write Python, with an agent such as Claude Code, Cursor or Copilot | [Agent instructions](#agent-instructions) | The agent reads a short guide and writes ordinary Mapyta code into your project |
| want a map and no code, in a chat app such as Claude Desktop | [MCP server](mcp.md) | The agent describes the map and the server builds the HTML file |

## The quickest start: let your agent set it up

Paste one of these prompts into your agent and it does the setup for you.

=== "I write Python with an agent"

    For Claude Code, Cursor, Copilot and other coding agents that work in your project:

    ```text
    Set up Mapyta in this project so you can build interactive maps for me.

    1. Install it: `uv add mapyta` if this project uses uv, otherwise
       `pip install mapyta`.
    2. Run `python -m mapyta agents` and read the guide it prints. Follow it
       whenever you write Mapyta code.
    3. Add a short "Maps" section to this project's agent instructions file
       (AGENTS.md, CLAUDE.md or the rules file this project already uses;
       create AGENTS.md if there is none) that says: use Mapyta for maps, and
       run `python -m mapyta agents` before writing Mapyta code.
    4. Prove that it works: build a small example map, save it as HTML, and
       tell me where the file is.
    ```

=== "I want maps without code"

    For coding agents and editors that can add an MCP server themselves:

    ```text
    Add the Mapyta MCP server to your MCP configuration for this project.

    It is a local stdio server, started with this command:

        uvx --from "mapyta[mcp]" mapyta-mcp

    If you do not start MCP servers in this project's folder, append `--root`
    followed by the absolute path of this folder, so the server can read my
    data files and write maps here.

    When the server is connected, call its `list_map_options` tool to check
    that it works, then tell me what I can ask you to map. If I have to
    restart or approve something first, tell me exactly what.
    ```

    Chat apps such as Claude Desktop cannot change their own configuration; for those, follow the
    [MCP server](mcp.md#install) page, which takes a minute.

Prefer to do it by hand, or want to know what these prompts set up? Read on.

## Agent instructions

The [agent guide](guide.md) is one page: the rules that prevent the usual mistakes, the API at a glance, and recipes that are run by
the test suite. It reaches an agent in four ways. Pick the one that fits how you work; they all carry the same text.

### From the installed package

The guide ships inside the package, so it always describes the version you have installed:

```bash
python -m mapyta agents
```

The lightest setup is to point your agent at that command. Add this to the `AGENTS.md`, `CLAUDE.md` or rules file of your project:

```markdown
## Maps

Use Mapyta for maps. Before writing Mapyta code, run `python -m mapyta agents` and follow the guide it prints.
```

To keep a copy in your project instead, write it to a file:

```bash
python -m mapyta agents --output docs/mapyta-agent-guide.md
```

### As an Agent Skill

A skill is loaded by the agent only when the task calls for it, so it costs nothing in conversations that are not about maps. Write the
skill where your agent looks for skills; for Claude Code that is:

```bash
# for this project
python -m mapyta agents --format skill --output .claude/skills/mapyta/SKILL.md

# for all your projects
python -m mapyta agents --format skill --output ~/.claude/skills/mapyta/SKILL.md
```

The same file is in the repository as
[`skills/mapyta/SKILL.md`](https://github.com/egarciamendez/mapyta/blob/main/skills/mapyta/SKILL.md). Run the command again after
upgrading Mapyta to refresh it.

### From the documentation site

For agents that read the web rather than your environment, the site publishes the documentation as Markdown, following the
[llms.txt](https://llmstxt.org) convention:

| File | Content |
|------|---------|
| [`llms.txt`](https://egarciamendez.github.io/mapyta/llms.txt) | A summary and a link to every page as Markdown |
| [`llms-full.txt`](https://egarciamendez.github.io/mapyta/llms-full.txt) | The agent guide and the whole tutorial in one file |

Every tutorial page is also available as Markdown at its own address with `.md` in place of the trailing slash, for example
`https://egarciamendez.github.io/mapyta/tutorial/choropleth.md`.

### In a prompt

For a one-off question, paste the output of `python -m mapyta agents` into the conversation, or give the agent the address of
`llms-full.txt`.

## MCP server

The [Mapyta MCP server](mcp.md) is for the other case: no Python, just a map. The agent sends a description of the map and gets an HTML
file back.

## Working on Mapyta itself

Agents that contribute to the Mapyta repository read [`AGENTS.md`](https://github.com/egarciamendez/mapyta/blob/main/AGENTS.md) in the
repository root: the commands, the architecture and the conventions of the code base.
