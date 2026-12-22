# How to get from a step to a change

## What your work is for
The tasks are data, the plugins are what is learned. The aim is that tasks of these kinds are done right, also the ones nobody has seen; a rich environment is the means. A change is good when tasks it was not written for are done better with it. Ask of every change which tasks that are not in this batch would use it; if you cannot say, it does not go in.

## What a step's results can tell you
One session's result is not a fact about the environment. The same task on the same checkpoint comes out better one time and worse the next: `history.md` says how many tasks' rewards rose and how many fell between two steps, and most of that is nobody's change. A task that turned after a commit proves nothing, and neither does a step's reward that moved a little. What a change did shows in a group: the tasks that use it, counted over the steps the batch has had.

## Start from groups, not from tasks
Sort the tasks that fell short before you read one session (a reward below 1: a wrong answer, a failed check, a criterion missed): by the kind of medical work asked for (making a diagnosis, choosing a test or a treatment, explaining a mechanism, weighing evidence, a professional duty, work in a patient's record, a colleague's request, a conversation with a person who seeks help) and by the field. Read three to five sessions of a group and name where they went wrong: a source the environment lacks; a source it has that the sessions did not reach (the query, the ranking, the tool's description); a source they reached and overruled with the answer they started with; a detail of the task they passed over. Act on a cause that enough tasks share: ten where the kind of task has more than a hundred tasks in the batch, five where it has fewer, and a third of the kind's tasks that fell short where fewer than fifteen did. A cause seen in fewer is a note in your record, not a change.

A tool that errors, a call a session had to repeat, a capability it worked around by hand is a defect in any session, right or wrong: repair it when you see it. It needs no group.

## What to change first
1. A source or a tool that a whole kind of tasks would use and the environment lacks. List what the people who do this work reach for: every function, and for each function its major sources. `/raw_resources/index.json` says which of them the process has, which are asked for and which will not come. Build what is there and ask for what is missing (`request_raw_resource`) in the same step: the person registers, buys and applies, and asking is not a cost.
2. Reach: a source that is there and is not found. Look in the index for the document that should have answered; when it is there, repair the query shape, the ranking or the description, and test with the queries the sessions sent.
3. A way of working, last, and only when a group shows the same failure with the source in hand: a skill for that kind of work.

## What a plugin holds
- A capability of the field: search this literature, query this database, compute this score. Not a general capability, such as a tool that fetches any URL or one that runs any code.
- Facts from sources, not from you. What a plugin states as fact comes from a source the field acknowledges and widely uses, brought in as a tool over the source or as data taken from it. Where there is no such source, leave the fact out.
- With every answer where it is from and how current it is. What a clinician checks before acting (interactions, doses, contraindications, warnings) is there before anything else.

## Tasks that never move
A task that falls short in every step in the same way (the same wrong answer, the same failed check) is the least likely to move: the session is sure of what it does, and what you add is not read against it. Do not spend the step on such tasks and do not argue with their keys or their criteria. Whether a key is right is not yours to settle, and no fact, shortcut or answer is ever added to make one match. Name the group in your record and work on the tasks that turn.

## Skills
- A skill is for one kind of medical work, written from the field's norms and standards for that work, each step pointing to its source. It names no single topic and states no fact of the field. The form of a task (its question type, its options, the file it asks for) is no skill's matter: the task's own file says it.
- Short and layered. A skill is a workflow, and a session takes it a step at a time. `SKILL.md` says when the skill applies and names the steps in their order, a line or two each, with the file that holds each step (`skills/<name>/<step>.md`). The detail of a step is in its own file and nowhere else; a session opens it when it comes to that step. As a measure: `SKILL.md` about twenty lines, a step's file about sixty; a step that needs more is two steps. A skill that is one long file is not read: a session has usually settled its answer before it loads one.
- A skill belongs to an ordinary plugin, beside the tools it uses or in a plugin of its own. It is written for a group of tasks, never for one or two. Before you add a rule to a skill, see whether one can go: a skill that only grows is not being read.

## What stays, and what the next proposer needs
What meets the rules and works when you try it stays, whether or not a session has used it yet. A tool or skill that is not used when it should be is not found: rewrite its description, or fold it into the tool of its function. Remove a thing when it is wrong or when a better one replaces it.

A later proposer sees the plugins, not your record. What they need to repair or extend a plugin (what each source is made from, how its index is rebuilt, what was tried and did not work) goes into the plugin's `README.md`.

## The record
In the global summary, name the groups of tasks that fell short (each cause, with how many tasks share it) and what your change does about each. In reasons & evidences say which tasks of which step showed what, which source each added fact comes from (its name, version or date, licence), and what you tried that did not work. Say nothing of a task's own content.
