---
name: deepseek-harness-docs
description: The DeepSeek Harness (dsh 0.2.1-rc.5) documentation -- plugins and bundles (package.json, cordis.patch.yml), tools (defineTool), MCP clients, skills, hooks/events, system prompt sections, config catalog, Cordis API. Read it before writing or changing a dsh plugin front.
---

# DeepSeek Harness documentation

The documentation of the dsh version this host runs, in `references/` next to this file (English pages; the table of contents is `references/llms.txt`, whose paths map to `references/<path>.md` without the leading language prefix).

Start with:
- `references/develop/basic/` -- a first plugin, a tool, plugin config, packaging (bundles)
- `references/develop/framework/` -- plugins, lifecycle, services, events
- `references/reference/config-catalog.md` -- every row's config
- `references/reference/tool-catalog.md`, `references/reference/subsystems/tools.md` -- tools
- `references/reference/subsystems/skills.md`, `system-prompt.md`, `session.md` -- skills, prompt, sessions
- `references/reference/cordis-api/` -- the Cordis API

Search with grep over `references/`. Plugins import dsh packages as peerDependencies (`@deepseek-ai/dsh-tools`, `@deepseek-ai/dsh-mcp-client`, ...); they resolve from the dsh installation at runtime.
