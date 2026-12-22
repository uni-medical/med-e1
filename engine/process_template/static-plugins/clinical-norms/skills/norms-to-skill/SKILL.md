---
name: norms-to-skill
description: "Before you write or change a skill for a kind of medical work (a history and examination, a differential diagnosis, choosing and reading tests, orders and prescriptions, documentation, handover, urgent care, consent, safety, appraising evidence), find the norms and standards that govern that work in the library of clinical norms and write the skill's steps from them, each step citing its norm and page."
---

# Writing a skill from the norms of the work

`/static-plugins/clinical-norms` is the library of the norms and standards of medical work: the frameworks that say
which activities a physician performs (the 13 AAMC Core EPAs) and the standards that say what doing each well means,
by kind of clinical task. It is yours: task sessions do not see it, and get what it sets out only through the skills
you write from it.

Ask it with `/static-plugins/clinical-norms/bin/norms`:
- `norms epas`: the activities, 1..13.
- `norms list --epa N` or `norms list --type <kind of task>`: the norms that govern an activity or a kind of task.
  `[not collected yet]` marks a norm whose text is not here, only its description.
- `norms find 'words' [--epa N] [--type ...]`: the pages that speak of something, best first, with the norm, the
  page and an extract.
- `norms show <id>`: what a norm is, what doing the work well means by it, its citation, its files.
- `norms read <id> --page N` (or `--pages A-B`): the pages themselves.

The way to work:
1. Name the kind of medical work the skill is for (not the form of a task): its activity (EPA) and its kind of
   clinical task.
2. List the norms that govern it, and read what they set out: `show`, then the pages `find` points to.
3. Write the skill's procedure, order, checks, stopping points and pitfalls as those norms set them out. Every step
   cites its norm: its title, its version or year, the page.
4. Where the norms say nothing on a point, the skill says so; it does not fill the point in. A fact of the field
   (a threshold, a dose, a criterion) still comes from the tool or source that holds it, and the skill points to that
   tool.
5. When the work needs a norm the library lacks, or one it lists as not collected, ask the person for it
   (`request_raw_resource` for the raw resource `clinical-norms`: an update of it).
