# bundles/evolve-proposer

The strategy of the step proposers: `prompts/*.md` follow the fixed part of a step proposer's system prompt, in the
order of their names. The outer proposer changes it after a cycle's validation, and nobody else does; its records are
in `evolutions/<run>/cycle-<k>/outer.md`. No session installs this directory: a step proposer has the strategy as its
prompt and does not see the directory, a task session does not see it either.
