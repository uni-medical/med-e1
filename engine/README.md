<h1 align="center">
  <a href="https://uni-medical.github.io/med-e1/">
    <img src="../.github/assets/engine-title.svg" width="100%" alt="med-e1 — Evolution Engine">
  </a>
</h1>

<p align="center">
  <a href="README_cn.md" title="简体中文"><strong>中文</strong></a> ·
  <a href="../README.md">Project</a> ·
  <a href="#run-one-cycle">Run</a> ·
  <a href="#reference">Reference</a>
</p>

The engine improves **plugins** while DeepSeek Harness stays fixed. A task agent tries a problem. A proposer reviews the session and submits a Git commit. The engine tests the revised plugins on fresh tasks before keeping the change.

<p align="center">
  <a href="#local-demo"><img src="../.github/assets/engine-try.svg" width="32%" height="46" alt="Try the local demo"></a>
  <a href="#install"><img src="../.github/assets/engine-host.svg" width="32%" height="46" alt="Set up a host"></a>
  <a href="#run-records"><img src="../.github/assets/engine-records.svg" width="32%" height="46" alt="Read run records"></a>
</p>

## Local demo

From the **repository root**, run this [test](tests/unit_test.py) on Linux with Git, Python 3.10+ and PyYAML. It simulates two cycles in a temporary Git repository. No root access, model key or Docker is needed.

```bash
/usr/bin/python3 \
  engine/tests/unit_test.py \
  -v -k a_run_from
```

Each cycle chooses between its starting version **A** and a candidate **B**. These scores are scripted for the test.

<img src="../.github/assets/engine-trace.svg" width="100%" height="172" alt="The baseline is 0.50. Cycle 1 keeps B at 0.60. Cycle 2 rejects B at 0.40 and keeps A at 0.60.">

Cycle 1 improves the score from **0.50** to **0.60** (`keeps B`). That winner becomes A in cycle 2. The new candidate scores only **0.40**, so A wins (`keeps A`). The log then says `the frontier moves`. The selected version becomes the starting point for future runs. A final **`OK`** means the test passed.

## How it works

[![Figure 2. A task agent uses the current plugins. A proposer reviews the results and edits the plugins. Validation selects a version, and an outer proposer revises the strategy for the next cycle.](../.github/assets/engine.png)](../.github/assets/engine.png)

**[Figure 2 from the paper](https://arxiv.org/abs/2612.35112)** · Select the diagram to zoom in.

1. **Step (1–4)** · Each task runs in its own session on the same plugin commit, called a **checkpoint**. A verifier scores the result. The step proposer reviews the batch and can submit one commit. A [gate](#the-proposers-commits) checks it before the next step.
2. **Cycle (5–6)** · After one or more steps on the same batch, validation compares the starting checkpoint **A** with the last checkpoint **B**. The run’s selection script picks one. The outer proposer can then revise the step proposer’s strategy for the next cycle.
3. **Run** · At the end of a run, you can compare the last selection with the **frontier**, the checkpoint used to start new runs. Only a winning candidate moves that branch.

The [paper](https://arxiv.org/abs/2612.35112) describes the study’s selection criteria. In your own run, [three scripts](#scoring-and-selection) define the metrics and decide which checkpoints to keep.

## Install

To **use the published plugins**, follow the [plugin guide](../README.md#install). The steps below are for running your own experiments with real model sessions. They assume Bash in the repository root and the default paths.

> [!IMPORTANT]
> Use a dedicated Ubuntu 22.04+ host as root. The [installer](install/install.sh) changes system packages, Docker, networking and firewall rules. It creates a proposer account and **1,024 task accounts**. Review the [pinned versions](install/versions.env) and check that UIDs 2000–3024 are available.

```bash
engine/install/install.sh
engine/install/install.sh --check
```

The check prints `the host is ready for the engine` when all checks pass. One run or end-to-end test can hold the host at a time.

<details>
<summary>Host state, storage and concurrency</summary>

- The installer prepares Docker and rootless Docker, Node.js, DeepSeek Harness (`dsh`), SSH keys and Dropbear, the `ae-holder` image and the `container-net` bridge. It blocks connections from the cluster to the host. Engine state lives in `/lib/auto-evolving`. An overlapping run exits when it cannot acquire `/run/auto-evolving.lock`.
- `AE_ROOT` defaults to the repository root. Before initialization you can link `raw_resources/`, `datasets/` and `plugins/blobs/` inside a process to existing directories on another disk. The engine checks these targets at initialization and startup. Use ordinary ownership and mode bits. A bind mount exposes its contents to recursive deletion.
- The outer proposer needs the real blob path. Avoid targets under `/usr`, `/etc`, `/root`, `/run`, `/tmp` or [paths reserved by the session](ae/process.py). A task gets no blob mount if its checkpoint references no blobs.
- `--batch-size` accepts 1–1,024. Task *i* runs as `task-<i>`. `--concurrency` limits how many sessions run at once and defaults to the batch size. Each active task holds a network namespace, private service network and web port through verification. Start small and budget for model calls, RAM and service containers.

</details>

## <a name="a-process"></a>Create a process

A **process** holds a plugin repository, tasks and the history of one or more runs. The following example creates `processes/demo/` from the [template](process_template/). You can prepare it locally before provisioning the host.

### Initialize the plugin repository

Choose the task and proposer models now. The two proposers share one model. Model names use `<provider>/<model>[,<effort>]`.

```bash
engine/bin/init_process --process-id demo \
  --model-effort-task deepseek/deepseek-flash \
  --model-effort-proposer deepseek/deepseek-flash

git -C processes/demo/plugins branch -v
```

You should see **`run-0`** and **`frontier`** pointing to the same commit. `processes/demo/configs.json` records the models and initial commit. A fresh process starts with the proposer strategy. It does **not** import the published [plugin library](../plugins/), the study’s tasks or its run history. To start from existing plugins, put them in `processes/demo/plugins/` **before** initialization, without a `.git` directory.

### Connect a model

Before the first real run, create `models.yml` at the repository root, run `chmod 600 models.yml` and replace the placeholder with your key. Keep this file and `processes/` local. The demo uses the same endpoint for both roles.

```yaml
endpoints:
  - id: main
    provider: deepseek
    api_key: "REPLACE_WITH_YOUR_KEY"
```

<details>
<summary>Custom endpoints, judge models and key handling</summary>

[Model resolution](ae/models.py) reads `AE_MODELS` if set. Each endpoint has a unique `id`, a `provider` and an `api_key`. An optional `models` list limits which model IDs it serves.

- **DeepSeek** uses the dedicated adapter. Set `base_url` for a compatible endpoint and omit `api`.
- **Other providers** use the pi-ai adapter. Built-in routes include `anthropic`, `openai`, `google`, `openrouter`, `xai`, `groq` and `mistral`. A custom route requires both `base_url` and `api`, for example `openai-completions`, `openai-responses` or `anthropic-messages`. Declare model capabilities in the adapter’s own format.
- **Judges only** can map a task’s model ID with `served_as` and an effort with `efforts`. This keeps the task definition stable if a provider uses another name. Session models reject these aliases.
- Each session receives only its own model key in its environment. The endpoint file stays on the host. Commit checks reject known keys.

</details>

### <a name="a-task"></a>Create tasks

Each task has a job in the experiment. Keep the three sets separate to see whether improvements generalize.

| Set | Question |
| --- | --- |
| `evolve` | What can the proposer improve? |
| `validate` | Should the next cycle start from A or B? |
| `evaluate` | Should the candidate replace the frontier? |

```bash
engine/bin/new_task --process-id demo --bench sample \
  --kind evolve --name alpha
engine/bin/new_task --process-id demo --bench sample \
  --kind validate --name beta
engine/bin/new_task --process-id demo --bench sample \
  --kind evaluate --name gamma
```

Each command copies the [task template](task_template/README.md) to `tasks/<kind>-tasks/<bench>/<name>/` inside the process. IDs follow `task_<bench>_<name>`, for example `task_sample_alpha`. They must be unique across all sets. Use lowercase letters, digits and hyphens.

**The template always scores zero.** Write instructions in `task/TASK.md` and replace `verify/verify_last.sh`. After the session, the verifier reads `$AE_WORKDIR` and writes `$AE_VERIFY_LAST/result.json`. A step averages the tasks’ `environment_reward` values from 0 to 1. Missing or invalid rewards count as zero.

```json
{"environment_reward": 0.75, "summary": "3/4"}
```

### Scoring and selection

Supply these files in `processes/demo/reproduce/run-1/verifications/`. Each run has its own directory. An evaluation-only run needs only the first script.

1. **Report** · `report_verification.sh` takes a checkpoint and prints one JSON object such as `{"scores":{"accuracy":0.8}}`.
2. **Select** · `select_validation.sh` reads the reports for A and B. The last line is `A` or `B`.
3. **Compare** · `compare_verification.sh` reads the frontier and candidate reports, in that order. Print `+` or `-` on the last line to adopt the candidate or keep the frontier.

**For the demo, run the snippet below once** to fill the three new task templates and create the scripts. For your own data, see [report inputs](#report-inputs) and the [reproduction guide](process_template/reproduce/README.md).

<details>
<summary><strong>Set up the three sample tasks and scoring scripts</strong></summary>

This uses the [test helpers](tests/make_engine_test.py) to check three small sums. It replaces the fresh instructions and verifiers under `demo`. Use it only with the empty templates above. It makes no model calls.

```bash
PYTHONPATH=engine/tests /usr/bin/python3 - <<'PY'
from make_engine_test import REPORT, SELECT, COMPARE, verify_file
from ae.process import Process

p = Process("demo")
for kind, name, question, answer in [
    ("evolve",   "alpha", "17 + 25", "42"),
    ("validate", "beta",  "19 + 34", "53"),
    ("evaluate", "gamma", "28 + 39", "67"),
]:
    task = p.task_dir(kind) / "sample" / name
    with (task / "verify/expected.txt").open("x") as expected:
        print(answer, file=expected)
    (task / "task/TASK.md").write_text(
        f"Compute {question}. Write only the integer to "
        "answer.txt in your working directory. Exact match scores 1.\n"
    )
    check = task / "verify/verify_last.sh"
    check.write_text(verify_file("answer.txt", answer))
    check.chmod(0o755)

hooks = p.reproduce / "run-1/verifications"
hooks.mkdir(parents=True)
for name, code in [
    ("report_verification.sh", REPORT),
    ("select_validation.sh", SELECT),
    ("compare_verification.sh", COMPARE),
]:
    path = hooks / name
    path.write_text(code)
    path.chmod(0o755)
PY
```

The sample keeps B only if its mean score improves. In the final comparison, a tie favors the candidate. A simple sum can score 1 immediately, so the frontier may stay put. Use these scripts in a fresh demo process. If you reuse task IDs after changing their contents, your report must also filter by task hash.

</details>

## <a name="a-run"></a>Run one cycle

On the [prepared host](#install), confirm that the model key, three tasks and [scoring scripts](#scoring-and-selection) are in place. The next command starts **real model sessions**. Use an interactive Bash shell and keep it open for both commands.

**1. Pause after validation.** The engine measures the baseline, runs two steps on one task, then compares A with B. `--cycle-steps` controls the length of a cycle. Without a stop condition an evolution run keeps starting new cycles.

```bash
run=(engine/bin/run_process --process-id demo --run-id run-1
     --evolve-tasks task_sample_alpha
     --validate-tasks task_sample_beta
     --evaluate-tasks task_sample_gamma
     --batch-size 1 --cycle-steps 2)

"${run[@]}" --break cycle-1:validate
```

Wait for `breakpoint cycle-1:validate`. **Exit code `3` is the expected pause.** Inspect `processes/demo/runs-data/validate-steps/validation.md` to see which version won.

**2. Finish the run.** In the same shell, compare that selection with the frontier. This skips the outer proposer.

```bash
"${run[@]}" --finish now
```

In the final record, `+` advances the frontier and `-` leaves it unchanged. If both versions look identical to a task session, the engine skips evaluation and records `=`.

<details>
<summary>Evaluate a specific checkpoint without evolving plugins</summary>

This separate run scores `run-0`, the initial commit. It reuses any matching results and leaves the frontier untouched. Use a fresh run ID and give it a copy of the reporting script.

```bash
mkdir -p processes/demo/reproduce/run-2/verifications
cp processes/demo/reproduce/run-1/verifications/report_verification.sh \
   processes/demo/reproduce/run-2/verifications/

engine/bin/run_process --process-id demo --run-id run-2 \
  --evaluate-tasks task_sample_gamma --batch-size 1 \
  --ckpt run-0
```

Omit `--ckpt` to score the current frontier. With `--ckpt` you can also set `--model-effort-task` to measure the same checkpoint with another configured model. A branch is resolved once, and `run.json` pins that commit even if the branch moves. Keep both options the same when resuming.

An evaluation-only run accepts task IDs from any set. Omit `--evolve-tasks`, `--validate-tasks`, `--cycle-steps`, `--finish` and `--redo`.

</details>

<details>
<summary>Run more cycles, pause, resume or undo a step</summary>

- **Continue** from the first pause with `"${run[@]}" --break cycle-2:validate` instead of finishing. The outer proposer can update the strategy on the next branch, `run-1_cycle-2`. Each cycle takes the next batch from the ordered list, wrapping around to fill it. Separate task IDs with commas. `--validate-repeats` and `--evaluate-repeats` default to 1.
- **Pause** after `step-3:tasks`, `step-3:propose`, `cycle-0:validate` or `cycle-2:outer` with `--break`. Repeat the flag for multiple stops. An unnumbered `tasks`, `propose`, `validate` or `outer` stops after every matching phase. Records store the boundary in `stopped_at`.
- **Resume** with the same run ID, task definitions, lists, batch size, cycle length and repeats. You can change concurrency and stop options. Ctrl+C or SIGTERM tears down the cluster and exits with `130`. On restart, completed tasks survive. Incomplete work moves to `unfinished/` and tasks with infrastructure failures are retried.
- **Finish** with `--finish now` to compare the last completed selection, `--finish cycle` to complete a cycle already in progress before comparison, or `--finish stop` to end without comparison. Between cycles, `--finish cycle` compares immediately. On a fresh run it can stop after the baseline.
- **Undo** with `--redo step-3:tasks` or `--redo step-3:propose` only before validation begins for the current cycle. This **deletes** the named phase and all later work, rewinds the branch and prunes newly orphaned blobs. The earliest requested phase wins. Remove `--redo` when resuming. The evaluation record lists `redos`.

</details>

## Run records

Start with the Git history, the per-cycle choices and the last lines of the run log.

```bash
git -C processes/demo/plugins log --oneline --graph --all -12
cat processes/demo/runs-data/validate-steps/validation.md
tail -n 20 processes/demo/reproduce/run-1/run/run.log
```

Under `processes/demo/runs-data/`, open the directory that answers your question.

- **What did the tasks do?** Check `evolve-steps/history.md` and the step’s `digest.md`.
- **Why did A or B win?** Compare `validate-steps/validation.md` with the reports in `validate-steps/run-1/reports/`.
- **Did the frontier move?** Check `compares` and `frontier_after` in `evaluate-steps/run-1/run-1-record-evaluate.json`.

<details>
<summary>Trace one task from a report to the session</summary>

1. Find the task ID and repeat in `validate-steps/validations.jsonl` or `evaluate-steps/evaluations.jsonl`. Match the [report inputs](#report-inputs).
2. Resolve `dir` relative to the process directory. Inspect `workdir/`, `verify_last/result.json`, `services/` and `engine/`. Pass the session directory to [`ae-transcript`](runtime/bin/ae-transcript) to read the trajectory. On a running host, [`ae-enter task-1`](bin/ae-enter) opens a root shell in that box.
3. For an evolution step, inspect `evolve-steps/<run>/step-<j>/step.json` for completed phases, `digest.json` for counted events and `proposer/` for the proposer’s session. The outer proposer’s record is in `validate-steps/<run>/cycle-<k>/outer/outer.json`.

Each stage keeps a `<run>-record-<stage>.json` under its run directory. `evaluate-steps/<run>/run.json` pins the run arguments and task hashes. Every invocation appends to `reproduce/<run>/run/run.log` under the process directory.

</details>

## Reference

[Reports](#report-inputs) · [Raw resources](#raw-resources) · [Session isolation](#what-a-session-sees) · [Commit gate](#the-proposers-commits) · [Tests](#tests) · [Source map](#source-map)

### Report inputs

`AE_RESULTS` points to a **process-wide** JSON Lines file. Select the rows for the current tasks, repeats and checkpoint before computing a mean. For each matching row, read `<AE_PROCESS_DIR>/<dir>/verify_last/result.json`.

<details>
<summary>Filter by task version, validation tree and evaluation model</summary>

- [`run.py`](ae/run.py) supplies `AE_PROCESS_DIR`, `AE_RUN_ID`, `AE_SET`, `AE_CKPT`, `AE_TREE`, `AE_MODEL`, `AE_TASKS`, `AE_REPEATS` and `AE_RESULTS`. Match `task_id` against the comma-separated list, `task_hash` against `run.json` and `repeat` against 1 through `AE_REPEATS`. Earlier runs may already have the required rows.
- **Validation** (`AE_SET=validate`) matches `tree` to `AE_TREE`. The task tree omits the proposer strategy and evolution records. When a judge is remapped, the key includes a `+j` suffix and ten hex digits. A new judge can require rescoring A as well as B. If A and B have identical task trees, the engine keeps A.
- **Evaluation** (`AE_SET=evaluate`) matches `ckpt` to `AE_CKPT` and `model` to `AE_MODEL`. Treat a missing `model` as the empty string for the default model. A different effort also counts as a different model.
- Reports can include `scores` (metric → 0–1), `labels` (metric → display name) and any other fields your scripts need. Keep diagnostic messages off the report’s standard output. Selection also receives `AE_A`, `AE_B` and `AE_CYCLE`. Comparison receives `AE_FRONTIER` and `AE_CANDIDATE`.

</details>

<details>
<summary>Task settings, web sessions and judge credentials</summary>

- [`task.engine.yml`](task_template/task.engine.yml) selects `profile`, permitted programs (`allow`), `native_tools`, optional `judge` and `verify_raw_resources`. [`task.patch.yml`](task_template/task.patch.yml) overrides plugin settings by row ID, including step limits and MCP configuration.
- For `profile: web`, open the private loopback URL from the log. From another machine, forward the port shown there, for example `ssh -L 39001:127.0.0.1:39001 <host>`. Type `/finish` in the session to trigger verification. The default profile is `headless`.
- The [verifier](task_template/README.md) runs as root in a separate box. It can read the specified resources at `/raw_resources/<id>/`. Missing resources block startup or verification. Restore them and resume. A configured `judge` passes the resolved endpoint, key, model and effort to the verifier. Keep credentials out of task files.
- `summary` in `result.json` is optional. The history shows up to 16 characters on one line beside the reward, for example `0.75:3/4`.

</details>

### <a name="a-raw-resource"></a>Raw resources

A raw resource holds original files or credentials outside the plugin repository. The [resource index](process_template/raw_resources/index.json) in each process tracks `id`, `status`, `get_idx` and `note`.

<details>
<summary>Fulfill a request, publish a new version or enable notifications</summary>

1. A proposer calls `request_raw_resource`. Read `raw_resources/<id>/get_<n>/request_human.md`. Only one request can be open per resource. The pending note is `human 正在找`. A previous version can stay active during an update unless the request disables it.
2. Add `human_response.md` and the originals under `files/`. Set `status` to `可用`, set `get_idx` to the new number and clear or update `note`. If unavailable, explain why and suggest a substitute. `不可用` with a non-pending note closes an unavailable request.
3. The next run writes `files_checksum` with hashes, sizes and paths. Keep sealed files unchanged and create a new `get_<n>` for updates. A plugin that declares `mount: true` in `raw_resources.yml` gives its services read-only access at `/raw_resources/<id>/`.
4. For optional Lark notifications, put the custom bot URL in the `lark-webhook` resource’s `files/lark_webhook` with mode `600`. Requests, validation results and waiting web sessions can trigger notifications. Set `AE_NOTIFY_WEBHOOK=off` to disable them.

</details>

## What a session sees

Each session runs under a dedicated account with isolated mount, process and network namespaces. The engine keeps final evaluation records out of all proposer sessions.

- **Task agent** — Reads its own `/task/` and a read-only checkpoint without Git history, strategy or evolution records. The engine saves its work directory and session state. It cannot see its verifier.
- **Step proposer** — Sees all evolution tasks and verifiers, the current cycle’s steps and filtered Git history, the strategy prompt and read-only raw resources. Validation tasks and earlier cycles stay hidden.
- **Outer proposer** — Sees all branches, evolution and validation tasks, verifiers and their histories. It can edit only the strategy and its change record. It has no raw resources, Docker or web tool.

<details>
<summary>Repository views, static plugins and service isolation</summary>

- The step proposer edits a clone of its filtered view. [`make_view` and `graft`](ae/gitx.py) map commits between that view and the full repository. Commit IDs can differ. The strategy is in `bundles/evolve-proposer/` and is never installed as a task plugin.
- Each [static plugin](process_template/static-plugins/) has a separate Git repository. The step proposer uses `ae-session`, `deepseek-harness-docs` and `clinical-norms`. The latter builds its index from the corresponding raw resource. The outer proposer loads only `ae-session`. The task profile excludes proposer-only plugins.
- Runs default to each static plugin’s `master`. Pin with `--static-commits static_<name>=<commit>,...`. [`engine/bin/update_static --process-id demo`](bin/update_static) commits template updates while preserving ignored build products. Resuming can pick up updated engine code and static plugins.
- Each plugin service runs as `<plugin>_<service>`. It sees that plugin, blobs and declared mounts. `ssh <service-id>` uses the session’s service account. [Image preparation](ae/images.py) layers the users, public keys and SSH server onto `service-image.tar.zst`. Concurrent loads of the same image share that work.
- A task’s own `back/<service>/` runs only on its slot’s private network. Services are removed before the next task takes the slot. A service startup failure yields `infra_error`, counts as zero in evolution and triggers up to three rounds of attempts in validation or evaluation.

</details>

## The proposers' commits

The [commit gate](ae/gate.py) checks what each proposer can change. Run [`ae-check --compose`](runtime/bin/ae-check) in a proposer session to check a change before submission.

<details>
<summary>Plugin changes, strategy changes and retries</summary>

**Step proposer.** Submit one commit on the current cycle branch. Change only plugins and append a record for each changed plugin at `evolutions/<run>/step-<j>/proposer.md`. Leave `bundles/` and past records intact. The gate checks new [plugin rule](runtime/lib/aerules.py) violations, keys, service image loading and task profile composition. Use [`ae-blob`](runtime/bin/ae-blob) for files over 10 MiB.

A missing or rejected commit gets one retry in the same clone with feedback. If it fails, the checkpoint stays unchanged. After rejection or undo, the engine removes only blobs introduced by that phase that no commit still references.

**Outer proposer.** On the next cycle’s branch, change only `bundles/evolve-proposer/prompts/*.md` and append `evolutions/<run>/cycle-<k>/outer.md` under the same bundle. Cite the evolution steps behind each edit. Leave at least one usable prompt and check it with [`ae-strategy-check`](runtime/bin/ae-strategy-check).

The strategy must omit task categories, validation-only text, validation task names, keys and the terms in the optional `verifications/forbidden_terms.txt` (one per line). A rejected commit gets one retry. If the proposer submits nothing, the existing strategy carries over.

</details>

## Tests

- **Local demo** — [Follow two cycles](#local-demo) as an ordinary Linux user.
- **Unit suite** — Run the [full suite](tests/unit_test.py) on a Linux host with root privileges for file ownership and network namespace tests. It uses temporary state without a cluster or model. The suite also exercises Git, rsync, `pdftotext`, Node.js and the installed `dsh` packages.

```bash
/usr/bin/python3 engine/tests/unit_test.py
```

<details>
<summary>End-to-end test on a dedicated host · 13 runs</summary>

**This test recreates `processes/engine-test/`.** Use a disposable [provisioned host](#install) as root. If `AE_TEST_SHARED` is set, the test also replaces the corresponding `engine-test_*` data directories. Allow about 20 minutes, depending on the host.

```bash
engine/tests/run_engine_test.sh
```

[The driver](tests/run_engine_test.sh) uses a [scripted model](tests/scripted_llm/) to exercise selection, gate retries, recovery, web tasks, isolated services, judge access, a 1,024-task batch, checkpoint evaluation and a second model. [The checker](tests/check_engine_test.py) verifies the records, session isolation, Git repository, blob store and host state. Inspect `processes/engine-test/reproduce/<run>/run/test-<part>.log` for each stage.

</details>

## Source map

- **Commands and setup** · [CLI](ae/cli.py) · [Processes](ae/process.py) · [Models](ae/models.py) · [Tasks](ae/taskconf.py) · [Resources](ae/rawres.py)
- **Decisions** · [Runs](ae/run.py) · [Steps](ae/step.py) · [Commit gate](ae/gate.py) · [History](ae/digest.py)
- **Runtime** · [Cluster](ae/cluster.py) · [Images](ae/images.py) · [Firewall](ae/firewall.py) · [Session tools](runtime/bin/)

[Back to the demo](#local-demo) · [Project README](../README.md) · [简体中文](README_cn.md)
