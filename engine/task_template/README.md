# Task template

Replace this title with a short description of the task. State what success looks like without identifying the source collection. **Do not download or integrate the question bank or its answers.**

The task agent reads only `task/` from this directory. The step proposer can also read the instructions here and the verifier for an evolution task.

## Prepare a task

1. Edit [`task/TASK.md`](task/TASK.md). Describe the deliverable, its path in the working directory, its format and the scoring rules. Put any public reference files beside it.
2. Replace [`verify/verify_last.sh`](verify/verify_last.sh). The default script always returns a zero reward. Keep private reference answers in `verify/`.
3. Set the profile, allowed programs and native tools in [`task.engine.yml`](task.engine.yml). Use [`task.patch.yml`](task.patch.yml) to change plugin settings by row ID, including `static_ae-session`.
4. If the task needs a private service, put its `build/Dockerfile`, `service-image.tar.zst`, `run_service.sh` and `service.yml` in `back/<service>/`. The service reads this directory at `/taskdir` and writes to `/out`.

## Return a score

After the session, the engine runs `sh verify_last.sh` as root in `/verify` in a separate box. Inspect the submitted files in `$AE_WORKDIR` and write `$AE_VERIFY_LAST/result.json`. For example, a submission that passes three of four equally weighted checks could earn the following result.

```json
{"environment_reward": 0.75, "summary": "3/4"}
```

`environment_reward` is a number from 0 to 1. For a binary task use 1 for success and 0 for failure. The step reward is the mean across the batch. Missing or invalid rewards count as zero. The optional `summary` appears next to the reward in the history, truncated to 16 characters on one line. The run’s report script can read additional fields or files.

## Verifier environment

| Variable | What it points to |
| --- | --- |
| `AE_TASK` | `/task`, the files the agent could read |
| `AE_VERIFY` | `/verify`, the verifier and reference answers |
| `AE_WORKDIR` | The agent’s submitted work |
| `AE_VERIFY_LAST` | The output directory for `result.json` and supporting files |
| `AE_DSH_HOME` | Session state for `ae-transcript "$AE_DSH_HOME" --json` |
| `AE_SERVICES_OUT` | One directory per task service containing its `/out` files |
| `AE_TASK_ID` | The ID `task_<bench>_<name>` |

Small result files appear in the step digest. The verifier can also reach the task’s own service with `ssh <service>`.

### Optional resources and judges

For a verifier-only resource, set `verify_raw_resources: [<id>]` in `task.engine.yml`. A run requires each listed resource to be available. The engine mounts the current files read-only at `/raw_resources/<id>/` in the verifier’s box. The task agent and its services do not receive this mount.

To use a model judge, set `judge: <provider>/<model>[,<effort>]`. The verifier receives `AE_JUDGE_PROVIDER`, `AE_JUDGE_BASE_URL`, `AE_JUDGE_API_KEY`, `AE_JUDGE_MODEL` and `AE_JUDGE_EFFORT`. An empty URL or effort selects the provider or model default. The model and effort reflect any aliases in the host’s `models.yml`. Keep keys out of task files and results.
