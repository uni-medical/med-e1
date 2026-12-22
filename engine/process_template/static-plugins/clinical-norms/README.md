# static_clinical-norms

The norms and standards of medical work, for the proposer alone: the frameworks that say which activities a physician
performs (organised by the 13 AAMC Core Entrustable Professional Activities) and the standards that say what doing
each of them well means (by kind of clinical task: diagnosis, prognosis, treatment, prescribing, prevention,
communication, documentation, safety, evidence, terminology). The proposer writes the skills of a kind of medical
work from them; task sessions do not see this plugin (formulation/r2/grills.md, grill-request 4: G43-G49).

- The texts are the raw resource `clinical-norms` (the collection as a person gathered it: its index.json, its
  README, a directory a norm with meta.md and files/).
- `build.py <the resource's files/>` builds the library's index here: `norms.sqlite` (the norms; the files; the pages
  of every collected PDF, with full-text search) and `norms.json` (its source and counts). git does not keep them:
  a process's copy is built in place, again when the resource has a new get.
- `bin/norms` asks it: `list`, `find`, `show`, `read`, `epas` (`bin/norms --help`).
- `skills/norms-to-skill`: how to write a skill of a kind of medical work from the norms.
