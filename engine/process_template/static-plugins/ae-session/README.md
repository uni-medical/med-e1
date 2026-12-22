# static_ae-session

What the engine adds to every session it starts. One plugin, one row (`static_ae-session`), three roles: `task`,
`proposer` (the step proposer) and `outer` (the outer proposer).

- `task/prompt.md`, `proposer/prompt.md` with `proposer/plugins.md`, `outer/prompt.md` with `outer/templates.md`: the
  fixed part of each role's system prompt, written from where the role's user stands: what it sees, what it may do,
  the rules and the facts of the mechanism that do not evolve. `<role>/persona.txt` is the line the prompt opens with.
- A step proposer's strategy (how to work) is evolvable and lives in the process's plugins:
  `bundles/evolve-proposer/prompts/`. The outer proposer changes it; the engine puts the files of the step's
  checkpoint where a step proposer's session reads them (`bundles` in the row), and they follow the fixed part. A
  task session and the outer proposer have no evolvable part.
- `lib/prompt.js` renders them (`{{name}}`, `{{#name}}...{{/name}}`, `{{^name}}...{{/name}}`), `lib/limits.js` holds a
  session to its step limit, `lib/skills.js` gives it the skills of the plugins its profile installs, `lib/finish.js`
  is `/finish` in a web task session.
- `proposer/tools.js`: the step proposer's structured tools: `write_skill`, `write_evolution_record`,
  `request_raw_resource`; the outer proposer has `write_evolution_record` alone.

Its whole configuration with the defaults is `Config` in `index.js` and `cordis.patch.yml`. The engine writes the row
for each session; a task's `task.patch.yml` may set `static_ae-session.task.headless` and `static_ae-session.task.mcp` (the MCP server of
one of the task's own services).
