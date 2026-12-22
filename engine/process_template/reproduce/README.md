# Reproduce a run

Keep the commands, task preparation scripts and scoring rules for each run here. The engine appends to the logs. Save your own commands as `init.sh` and `run.sh` if you want to replay them.

## Before the first run

- Keep the `init_process` command in `init/init.sh`. The command writes `init/init.log`.
- For each `run-<i>/`, store the scripts that turn `datasets/` into evolution, validation and evaluation tasks in `integrate-tasks/`. Rerunning them should produce the same task files.
- Supply the scoring scripts in `run-<i>/verifications/` before starting `run_process`. The engine runs them from the process directory.
- Record the invocation in `run-<i>/run/run.sh`. Each start or resume appends to `run-<i>/run/run.log`.

## Required scripts

An evaluation-only run needs the first script. An evolution run needs all three.

1. **Report** · `report_verification.sh <checkpoint>` prints a single JSON object with metrics, for example `{"scores":{"accuracy":0.8}}`. An optional `labels` object maps metric names to display names. Send diagnostic messages to standard error.
2. **Select** · `select_validation.sh <A.json> <B.json>` chooses between the cycle’s starting checkpoint and its final checkpoint. Print `A` or `B` on the last line.
3. **Compare** · `compare_verification.sh <frontier.json> <candidate.json>` decides whether to move the frontier. Print `+` to adopt the candidate or `-` to keep the current frontier on the last line.

An optional `forbidden_terms.txt` in the same directory lists terms to exclude from outer proposer commits, one per line.

## Read the right results

`AE_RESULTS` is a JSON Lines file shared across runs. Use `AE_PROCESS_DIR` and `AE_RUN_ID` to find `runs-data/evaluate-steps/<run>/run.json` and its `task_hashes`.

- Filter by `task_id` in `AE_TASKS` (comma-separated), matching `task_hash`, and `repeat` from 1 to `AE_REPEATS`.
- For `AE_SET=validate`, match `tree` to `AE_TREE`.
- For `AE_SET=evaluate`, match `ckpt` to `AE_CKPT` and `model` to `AE_MODEL`. A missing model means the process default, represented by an empty string.
- Read each matching row’s `dir` relative to `AE_PROCESS_DIR`. Its `verify_last/result.json` contains the task’s score.

A matching result may come from a previous run. Filtering only by run ID would omit those results.
