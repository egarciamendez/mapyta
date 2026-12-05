# Mapyta with AI agents

Most maps are now written by asking a coding agent for one. Mapyta ships what such an agent needs, so the first answer is the right one
instead of a guess at the API.

There are two ways to work, and they suit different people:

| You... | Use | What happens |
|--------|-----|--------------|
| write Python, with an agent such as Claude Code, Cursor or Copilot | [Agent instructions](#agent-instructions) | The agent reads a short guide and writes ordinary Mapyta code into your project |
| want a map and no code, in a chat app such as Claude Desktop | [MCP server](mcp.md) | The agent describes the map and the server builds the HTML file |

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
