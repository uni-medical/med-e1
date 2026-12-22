#!/usr/bin/env bash
# run_engine_test.sh -- the engine's end-to-end test. It needs the host to itself: it does not start while a run
# holds /run/auto-evolving.lock, and holds that lock itself until it ends. Every session follows a script (tests/engine_test_scripts.py, served by
# tests/scripted_llm), so the engine's mechanisms are gone through the same way every time and no model is called.
# Each part's output and what it left on the host are kept beside the run's own log: reproduce/<run>/run/test-<part>.*
#
#   engine/tests/run_engine_test.sh [--skip-unit] [--from run-2|run-3|run-4|run-5|run-6|run-7|run-8|run-9|run-10|run-11|run-12|run-13|check]
#
#  1. the unit tests (tests/unit_test.py)
#  2. processes/engine-test from nothing (tests/make_engine_test.py --force). With AE_TEST_SHARED=<directory>, its
#     raw_resources, datasets and plugins/blobs are links to <directory>/engine-test_*: a process that goes on from
#     another has them so. The layered service images are removed from the host's docker, so the engine must load
#     them from their tars
#  3. run-1: two cycles of 2 evolve steps of 2 tasks, 2 at once; 2 validate tasks, twice each; 7 evaluate tasks. One
#     command, run again and again, with the breakpoints step-1:tasks, validate and outer:
#       part 1   the checkpoint the run starts from is validated (cycle 0)           (exit 3)
#       part 2   stops after step-1's tasks                                          (exit 3)
#       part 3   step-1's proposers (the first commits nothing, the second builds a plugin with a service and asks
#                for a raw resource), step-2 (one of its tasks is half right; its proposer removes a plugin), then
#                cycle 1 is validated: its last checkpoint is better than where it began, and is kept   (exit 3)
#       part 4   cycle 1's outer proposers, on the next cycle's branch: the first commits what its gate refuses (a
#                plugin, a validation task named in the strategy), the second repairs it               (exit 3)
#       part 5   it is killed in step-3's tasks: task-2 has ended, task-1's session waits for its model
#                                                                                    (exit 130; the cluster is gone)
#       part 6   step-3's tasks go on task by task (task-2 is kept, task-1 done again), its proposer (the first of
#                the second cycle: it sees nothing of the first; a commit the gate refuses, then its repair: the blob
#                that only the refused commit linked leaves the store), step-4 (no commit), --break step-4:propose
#                                                                                    (exit 3)
#       part 7   --redo step-4:propose --break step-4:propose: that phase once more (what the earlier one left is
#                removed, not put aside); an orphan planted in the blob store before it stays there (the store
#                may be shared: the engine removes only what a step of its own brought in) (exit 3)
#       part 8   --finish cycle, while cycle 2 is under way: the cycle is validated first (its last checkpoint is
#                worse, so where it began is kept and its commits are left behind; no outer proposer follows), then
#                what was kept is compared with the frontier (one evaluation ends on a provider failure and is run
#                again; the verdict is +), and the run ends                           (exit 0)
#  4. run-2: an evaluate-only run with the same tasks: every result is there already, no step runs
#  5. run-3: an evaluate-only run with 2 repeats, 3 tasks a step, one at a time (--concurrency 1)
#  6. run-4: an evaluate-only run of one task that a person does with the session in a browser. The test plays the
#     person (tests/web_person.py): it opens the address the engine printed, says what to write, types /finish
#  7. run-5: a run the person stops. One cycle of one step: no proposer commits anything, so there is nothing to
#     validate again and where the cycle began is kept; its outer proposer leaves the strategy as it is (exit 3 at
#     cycle-1:outer). Then --finish stop: the run ends as it stands, without a compare (exit 0)
#  8. run-6: one evolve step with a batch as large as the host's task users allow (MAX_TASK_USERS of ae/util.py: as
#     many tasks, each done by its own user), 16 sessions at once on 16 network slots; each session says who it is
#     there; the proposer commits nothing (exit 3 at step-1:propose). Then --finish now: what the last validation
#     kept is the frontier itself, so nothing is compared, and the run ends (exit 0)
#  9. run-7: 3 evolve steps whose proposers commit a blob each, and --redo to an earlier step. One command, with
#     other breakpoints and redos each time; after each part what the run looks like on disk is noted
#     (test-run-7.<n>.state.json):
#       part 1   steps 1 and 2, and step-3's tasks                                   (exit 3)
#       part 2   --redo step-1:propose: step-2 and step-3 count no more (their directories, records, commits and
#                blobs are gone), step-1's proposer once more, then step-2's tasks   (exit 3)
#       part 3   --redo step-1:tasks: step-2 counts no more, step-1 from its tasks   (exit 3)
#       part 4   the run goes on to the end of its cycle (3 steps) and validates it; its outer proposer commits
#                nothing; a second cycle of 3 steps whose proposers commit nothing, so nothing is validated
#                (exit 3 at cycle-2:validate)
#       part 5   --finish cycle: what the last validation kept is the frontier itself, and the run ends (exit 0)
# 10. run-8: an evaluate-only run of two tasks on one network slot (--concurrency 1): the first has a service of
#     its own on the slot's LAN, the second looks for it there after it
# 11. run-9: an evaluate-only run of two tasks: the first declares a raw resource its verify_last reads
#     (task.engine.yml verify_raw_resources) and a judge (judge), the second neither. Each verify_last says what of
#     the raw resources and of a judge its box has, each session what its own view has
# 12. run-10: an evaluate-only run of two tasks whose own services come from the same image, started together on a
#     host without that image layered (it is removed first): both services run (the layering is done once)
# 13. run-11: an evaluate-only run of a task whose own service does not start: no session, no result; its place is
#     evaluated again, and after three rounds the run stops                       (exit 1)
# 14. run-12: an evaluate-only run given a checkpoint that is not the frontier (--ckpt run-1_cycle-2, the cycle whose
#     commits were left behind): that checkpoint is evaluated (a second repeat of two tasks, one of which reads its
#     answer from a plugin's data) and reported, nothing is compared, and the frontier does not move
# 15. run-13: the same checkpoint and the same two tasks with another model (--model-effort-task): what run-12 left
#     of that checkpoint is the process's own model's, so both tasks are done, by sessions of the model the run
#     names, with that model's key; its results say `model`, and its report counts them alone
# 16. tests/check_engine_test.py checks what the runs left
set -euo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH
export AE_NOTIFY_WEBHOOK=off          # nobody is told of the test's requests
export AE_EVALUATE_RETRY_WAIT=2
# One run a host, and the test is several runs in a row: it holds the host's lock from here to its end (every
# run_process it starts goes on under this lock: AE_LOCK_FD), so no run starts between two of its parts, and it does
# not start while a run is there.
exec 9>>/run/auto-evolving.lock
if ! flock -n 9; then
  echo "the engine's test and a run never go at the same time: /run/auto-evolving.lock is held ($(cat /run/auto-evolving.lock))" >&2
  exit 2
fi
echo "the engine's test pid=$$ since=$(date -u +%Y-%m-%dT%H:%M:%SZ)" >/run/auto-evolving.lock
export AE_LOCK_FD=9
ENGINE=$(cd "$(dirname "$0")/.." && pwd)
PID=engine-test
P=${AE_ROOT:-$(cd "$ENGINE/.." && pwd)}/processes/$PID
STATE=${AE_STATE:-/lib/auto-evolving}
SKIP_UNIT=0
FROM=start
while [ $# -gt 0 ]; do
  case "$1" in
    --skip-unit) SKIP_UNIT=1; shift ;;
    --from) FROM=$2; shift 2 ;;
    *) echo "unknown argument $1" >&2; exit 2 ;;
  esac
done
export AE_MODELS=$P/reproduce/init/models.yml      # the test's own models file (tests/make_engine_test.py)
EVOLVE=task_arith_sum-csv,task_text_word-count,task_shell_whoami,task_shop_basket-total
VALIDATE=task_val_v-plugins,task_val_v-constant
EVALUATE=task_arith_mean-csv,task_data_constant,task_limits_tiny,task_verify_broken,task_tools_no-shell,task_docker_info,task_flaky_provider
RUN=$ENGINE/bin/run_process
# out <part>: where a part's log (.log) and what it left (.json) go: beside the run's own log, reproduce/<run>/run/
out() { mkdir -p "$P/reproduce/${1%%.*}/run"; echo "$P/reproduce/${1%%.*}/run/test-$1"; }
say() { echo "[engine-test $(date +%H:%M:%S)] $*"; }
left() {     # what a run must not leave on the host, as one JSON line
  printf '{"containers": %s, "networks": %s, "chains": %s, "cgroups": %s, "clusters": %s, "mounts": %s}' \
    "$(docker ps -aq --filter label=org.auto-evolving.cluster | wc -l)" \
    "$(docker network ls -q --filter label=org.auto-evolving.cluster | wc -l)" \
    "$(iptables -w -S 2>/dev/null | grep -c '^-N AE-' || true)" \
    "$(find /sys/fs/cgroup/ae -mindepth 1 -type d 2>/dev/null | wc -l)" \
    "$(ls "$STATE/clusters" 2>/dev/null | wc -l)" \
    "$(grep -c " $STATE/clusters/" /proc/self/mounts || true)"
}
part() {     # <name> <expected exit code> <command...>: one invocation; its log, its exit code, what it left, when it ended
  local name=$1 want=$2 code=0 ended; shift 2
  "$@" >"$(out "$name").log" 2>&1 || code=$?
  ended=$(date +%H:%M:%S)
  printf '{"exit": %s, "expected": %s, "left": %s, "ended": "%s"}\n' "$code" "$want" "$(left)" "$ended" >"$(out "$name").json"
  say "$name: exit $code (expected $want)"
}

if [ "$FROM" = start ]; then
  if [ "$SKIP_UNIT" = 0 ]; then
    say "unit tests"
    /usr/bin/python3 "$ENGINE/tests/unit_test.py"
  fi
  say "making $P"
  /usr/bin/python3 "$ENGINE/tests/make_engine_test.py" --force
  docker images --format '{{.Repository}}:{{.Tag}}' | { grep -E '^ae/engine-test/' || true; } | xargs -r docker rmi -f >/dev/null
  RUN1=("$RUN" --process-id $PID --run-id run-1 --evolve-tasks $EVOLVE --validate-tasks $VALIDATE --evaluate-tasks $EVALUATE
        --batch-size 2 --cycle-steps 2 --validate-repeats 2 --evaluate-repeats 1)
  B1=(--break step-1:tasks --break validate --break outer)
  say "run-1"
  part run-1.1 3 "${RUN1[@]}" "${B1[@]}"
  part run-1.2 3 "${RUN1[@]}" "${B1[@]}"
  part run-1.3 3 "${RUN1[@]}" "${B1[@]}"
  part run-1.4 3 "${RUN1[@]}" "${B1[@]}"
  # part 5: killed in step-3's tasks, once task-2 has ended and while task-1's session waits for its model (the
  # scripted model answers it only after 20 seconds). What task-2 left is noted: the run that goes on keeps it
  "${RUN1[@]}" "${B1[@]}" >"$(out run-1.5).log" 2>&1 &
  pid=$!
  S3=$P/runs-data/evolve-steps/run-1/step-3
  for _ in $(seq 1 1800); do
    [ -d "$S3/task-1/dsh_home/sessions" ] && [ -f "$S3/task-2/engine/meta.json" ] && break
    kill -0 $pid 2>/dev/null || break
    sleep 0.5
  done
  sleep 1
  cp "$S3/task-2/engine/meta.json" "$(out run-1.5).task-2-meta.json" 2>/dev/null || true
  t0=$(date +%s.%N)
  kill -TERM $pid 2>/dev/null || true
  code=0; wait $pid || code=$?
  printf '{"exit": %s, "expected": 130, "left": %s, "seconds_to_stop": %.1f}\n' "$code" "$(left)" \
    "$(echo "$(date +%s.%N) - $t0" | bc)" >"$(out run-1.5).json"
  say "run-1.5: killed in step-3 (exit $code)"
  part run-1.6 3 "${RUN1[@]}" "${B1[@]}" --break step-4:propose
  # what is in the blob store and is not this process's doing (the store may be shared with another process)
  orphan=$(printf 'engine test: an orphan\n' | sha256sum | cut -d' ' -f1)
  printf 'engine test: an orphan\n' >"$P/plugins/blobs/$orphan.txt"
  printf 'half a copy' >"$P/plugins/blobs/.$orphan.bin.tmp"
  part run-1.7 3 "${RUN1[@]}" --redo step-4:propose --break step-4:propose
  part run-1.8 0 "${RUN1[@]}" --finish cycle
  FROM=run-2
fi
if [ "$FROM" = run-2 ]; then
  say "run-2 (evaluate-only: everything is there already)"
  part run-2 0 "$RUN" --process-id $PID --run-id run-2 --evaluate-tasks $EVALUATE --batch-size 2
  FROM=run-3
fi
if [ "$FROM" = run-3 ]; then
  say "run-3 (evaluate-only: a second repeat, 3 tasks a step, one at a time)"
  part run-3 0 "$RUN" --process-id $PID --run-id run-3 --evaluate-tasks $EVALUATE --batch-size 3 --evaluate-repeats 2 --concurrency 1
  FROM=run-4
fi
if [ "$FROM" = run-4 ]; then
  say "run-4 (a web session: the test plays the person)"
  "$RUN" --process-id $PID --run-id run-4 --evaluate-tasks task_web_person --batch-size 1 >"$(out run-4).log" 2>&1 &
  pid=$!
  url=
  for _ in $(seq 1 600); do
    url=$(sed -n 's/.*a web session waits for a person at \([^ ]*\).*/\1/p' "$(out run-4).log" | head -1)
    [ -n "$url" ] && break
    kill -0 $pid 2>/dev/null || break
    sleep 0.5
  done
  # the person: opens the address (from the host, through the published port), tells the session what to write,
  # and types /finish (tests/web_person.py, over the API the browser uses)
  /usr/bin/python3 "$ENGINE/tests/web_person.py" "$url" --say "Write 'from the person' to answer.txt." \
    --wait-for "$P/runs-data/evaluate-steps/run-4/step-c1-1/task-1/workdir/answer.txt" >"$(out run-4.person).json" 2>&1 || true
  grep -q '"finish": "success"' "$(out run-4.person).json" || kill -TERM $pid 2>/dev/null || true     # (never wait for a person)
  code=0; wait $pid || code=$?
  printf '{"exit": %s, "expected": 0, "left": %s}\n' "$code" "$(left)" >"$(out run-4).json"
  say "run-4: exit $code (expected 0)"
  FROM=run-5
fi
if [ "$FROM" = run-5 ]; then
  say "run-5 (a run the person stops: a cycle without a commit, then --finish stop)"
  RUN5=("$RUN" --process-id $PID --run-id run-5 --evolve-tasks $EVOLVE --validate-tasks $VALIDATE --evaluate-tasks $EVALUATE
        --batch-size 2 --cycle-steps 1 --validate-repeats 2)
  part run-5.1 3 "${RUN5[@]}" --break cycle-1:outer
  part run-5.2 0 "${RUN5[@]}" --finish stop
  FROM=run-6
fi
if [ "$FROM" = run-6 ]; then
  N=$(cd "$ENGINE" && /usr/bin/python3 -c 'from ae.util import MAX_TASK_USERS; print(MAX_TASK_USERS)')
  say "run-6 (a batch as large as the host's task users allow: $N tasks, 16 at once)"
  RUN6=("$RUN" --process-id $PID --run-id run-6 --evolve-tasks "$(seq -s, -f 'task_bulk_n-%g' 1 "$N")" --validate-tasks $VALIDATE
        --evaluate-tasks task_arith_mean-csv --batch-size "$N" --cycle-steps 1 --validate-repeats 2 --concurrency 16)
  part run-6.1 3 "${RUN6[@]}" --break step-1:propose
  part run-6.2 0 "${RUN6[@]}" --finish now
  FROM=run-7
fi
if [ "$FROM" = run-7 ]; then
  say "run-7 (--redo to an earlier step: what came after it counts no more)"
  RUN7=("$RUN" --process-id $PID --run-id run-7 --evolve-tasks $EVOLVE --validate-tasks $VALIDATE --evaluate-tasks task_arith_mean-csv
        --batch-size 2 --cycle-steps 3 --validate-repeats 2)
  state() {    # <part>: what run-7 looks like on disk after a part, as one JSON object
    /usr/bin/python3 - "$P" >"$(out "$1").state.json" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

p = Path(sys.argv[1])
evo = p / 'runs-data/evolve-steps/run-7'


def git(*args):
    return subprocess.run(['git', '-c', 'safe.directory=*', '-C', str(p / 'plugins'), *args], capture_output=True, text=True).stdout.strip()


def load(f):
    try:
        return json.loads(Path(f).read_text())
    except (OSError, ValueError):
        return {}


rec = load(evo / 'run-7-record-evolve.json')
print(json.dumps({
    'dirs': sorted(str(d.relative_to(evo)) for pat in ('step-*', 'step-*/proposer', 'step-*/unfinished/*') for d in evo.glob(pat)),
    'steps': [{k: s.get(k) for k in ('idx', 'status', 'commit_before', 'commit_after', 'reward')} for s in rec.get('steps') or []],
    'evolve_record_keys': sorted(rec),
    'redos': load(p / 'runs-data/evaluate-steps/run-7/run-7-record-evaluate.json').get('redos') or [],
    'frontier': git('rev-parse', 'refs/heads/frontier'),
    'tip': git('rev-parse', 'refs/heads/run-7_cycle-1'),
    'commits': git('rev-list', '--reverse', 'refs/heads/run-7_cycle-1', '--not', 'refs/heads/frontier').split(),
    'tables': sorted(git('ls-tree', '-r', '--name-only', 'refs/heads/run-7_cycle-1', 'textkit/assets/').split()),
    'blobs': sorted(f.name for f in (p / 'plugins/blobs').iterdir()),
    'tasks_began': {str(m.relative_to(evo)): load(m).get('started_at') for m in sorted(evo.glob('step-*/task-*/engine/meta.json'))},
    'cycles': [{k: c.get(k) for k in ('idx', 'a', 'b', 'kept', 'validate')} for c in load(p / 'runs-data/validate-steps/run-7/run-7-record-validate.json').get('cycles') or []],
}))
PY
  }
  part run-7.1 3 "${RUN7[@]}" --break step-3:tasks
  state run-7.1
  part run-7.2 3 "${RUN7[@]}" --redo step-3:tasks --redo step-1:propose --break step-2:tasks
  state run-7.2
  part run-7.3 3 "${RUN7[@]}" --redo step-1:tasks --break step-1:tasks
  state run-7.3
  part run-7.4 3 "${RUN7[@]}" --break cycle-2:validate
  state run-7.4
  part run-7.5 0 "${RUN7[@]}" --finish cycle
  state run-7.5
  FROM=run-8
fi
if [ "$FROM" = run-8 ]; then
  say "run-8 (one network slot: a task's own service is gone before the next task takes the slot)"
  part run-8 0 "$RUN" --process-id $PID --run-id run-8 --evaluate-tasks task_lan_shop,task_lan_after --batch-size 2 --concurrency 1
  FROM=run-9
fi
if [ "$FROM" = run-9 ]; then
  say "run-9 (what a task's verify_last reads of the raw resources is in its box only)"
  part run-9 0 "$RUN" --process-id $PID --run-id run-9 --evaluate-tasks task_judge_with-key,task_judge_without --batch-size 2 --concurrency 1
  FROM=run-10
fi
if [ "$FROM" = run-10 ]; then
  say "run-10 (two tasks that start together need the same image of a service of their own)"
  docker images --format '{{.Repository}}:{{.Tag}}' | { grep -E '^ae/engine-test/task/twin:' || true; } | xargs -r docker rmi -f >/dev/null
  part run-10 0 "$RUN" --process-id $PID --run-id run-10 --evaluate-tasks task_twin_a,task_twin_b --batch-size 2 --concurrency 2
  FROM=run-11
fi
if [ "$FROM" = run-11 ]; then
  say "run-11 (a task whose own service does not start: no session, no result; the run stops)"
  part run-11 1 "$RUN" --process-id $PID --run-id run-11 --evaluate-tasks task_broken_service --batch-size 1
  FROM=run-12
fi
if [ "$FROM" = run-12 ]; then
  say "run-12 (--ckpt: a checkpoint that is not the frontier is evaluated and reported; the frontier stays)"
  part run-12 0 "$RUN" --process-id $PID --run-id run-12 --evaluate-tasks task_arith_mean-csv,task_data_constant --batch-size 2 \
    --evaluate-repeats 2 --ckpt run-1_cycle-2
  FROM=run-13
fi
if [ "$FROM" = run-13 ]; then
  say "run-13 (--model-effort-task: the same checkpoint with another model; its results are its own)"
  part run-13 0 "$RUN" --process-id $PID --run-id run-13 --evaluate-tasks task_arith_mean-csv,task_data_constant --batch-size 2 \
    --ckpt run-1_cycle-2 --model-effort-task deepseek/other-flash,low
fi
say "checking"
/usr/bin/python3 "$ENGINE/tests/check_engine_test.py"
