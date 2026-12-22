# What a prompt file is

The strategy is the files `prompts/*.md` of `bundles/evolve-proposer`, in the order of their names: together they are the second part of a step proposer's system prompt, after the part that is fixed (`/static-plugins/ae-session/proposer/prompt.md` and `plugins.md`). You may change, add and remove files; at least one stays.

A prompt file is a template, rendered when a step proposer's session starts: `{{name}}` is a value, `{{#name}}...{{/name}}` is kept when the value is set (a list: has items), `{{^name}}...{{/name}}` when it is not. The values: `run`, `step`, `branch`, `workdir`, `stepDir`, `tasks`, `services`, `maxSteps`, `cycleSteps`. Write "there is none" for a list that may be empty rather than an empty list followed by how to use it.

Before you change the strategy, read what a step proposer is told: the fixed part of its prompt, and the system prompt at the start of one of its sessions (`ae-transcript`).
