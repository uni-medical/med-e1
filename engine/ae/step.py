"""One step of a run on the run's cluster: a batch of tasks on one checkpoint, and in an evolve step the proposer.
And the outer proposer of a cycle (Outer, at the end of this file).

    <step-dir> = runs-data/<evolve|evaluate>-steps/<run>/step-<idx>
                 runs-data/validate-steps/<run>/cycle-<k>/step-<n>       (a step of a validation)
        step.json                       the step's phases that ended, and what each left (how a step goes on)
        digest.json, digest.md          what the sessions did, counted (ae/digest.py)
        task-<i>/
            workdir/                    the session's working directory: the deliverables
            dsh_home/                   the harness's own: the session's log; profiles/ is root's
            verify_last/                what the task's verify/verify_last.sh left
            services/<svc>/             what the task's own services wrote into /out
            engine/                     the engine's: the session's patch and first message, its output, meta.json
        proposer/                       (evolve steps)
            view/                       what it sees as /plugins: the commits of its cycle, each without what a
                                        step proposer does not see (ae/gitx.py make_view)
            strategy/                   the strategy it works by, as its prompt reads it
            workdir/                    its clone of the view, on run-<i>_cycle-<k>; gone once its commit is in
            dsh_home/  engine/          (engine/history.md: its cycle's steps)
            requests/                   where its tools hand requests to the engine

Phase `tasks`. The plugin services become those of the checkpoint and start clean. Then the tasks, as many at a
time as the cluster has network slots: the i-th task is done by the user task-<i>, on a slot that is free when it
starts, so one that takes long holds only its own slot. For a task: its own services start on the slot's LAN (when
one does not, the task has no session: it ended on a failure of the infrastructure, r2 grills G40); a box
with the task's view, in the slot's network; the dsh profile, made by root; the session, as the user; the box goes;
verify_last runs as root in a box of its own that holds this task and nothing else (but the raw resources the task
declares for it), in the same slot (it reaches the task's own services); the task's services go, and what the user
left in the plugin services; the slot is free again.
Then the digest.

Phase `propose` (evolve). A step proposer sees its own cycle and nothing before it: the history of its cycle's steps
is written; /plugins is a view of the plugins repository that begins where the cycle began, without the strategy
(bundles/evolve-proposer: it is the second part of its prompt, and not its to change) and without the evolution
records of earlier cycles; of the evolve steps it has its cycle's. In its box: a clone of that view in its working
directory, on the cycle's branch; its profile; its rootless docker; its session. While it works, the engine carries
out the requests its tools make (a raw resource asked of a person). When it ends, the engine takes the branch's new
commit, puts it onto the repository's own commit with what the view left out put in again (ae/gitx.py graft), takes
the blobs it links to, and puts it through the gate (ae/gate.py). Through: the cycle's branch moves to it and it is
the checkpoint of the next step. Not through, or no commit: one more proposer goes on in the same clone with what
was wrong; when that one fails too, the step has no evolution.

A phase that ended is on disk (step.json, written when the step begins and whenever a phase ends): a step that
stops between its phases, or is killed in one, goes on from the last phase that ended, and what the unfinished one
had begun is put aside. A tasks phase that had not ended goes on task by task: a task the earlier attempt finished
is kept as it is (its engine/meta.json is written last), unless its session ended on a failure of the
infrastructure; the other tasks' directories are put aside (unfinished/) and those tasks done again. A phase that
--redo does again is another matter (undo_step, ae/run.py): what it left counts no more and is removed before the
step goes on.
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from . import digest, dshcfg, gate, gitx, models, notify, rawres, taskconf
from .cluster import BOX_PATH, ENGINE_PATH, Box, Cluster
from .process import Process
from .util import (PROPOSER, RUNTIME, AeError, free_name, log, read_json, run, stamp, task_user, uid_of, utcnow,
                   write_json, write_text)

sys.path.insert(0, str(RUNTIME / 'lib'))
import aerules  # noqa: E402

PHASES = ('tasks', 'propose')
STRATEGY_IN_BOX = '/opt/ae-strategy'       # where a step proposer's session reads its strategy (evolve-proposer/prompts/)
VIEW_ROOT_MESSAGE = 'the checkpoint this batch started from\n'
OUTER_STATE = 'outer.json'
OUTER_KICKOFF = ('Cycle {cycle} has been validated. Change the step proposers\' strategy as your system prompt describes, '
                 'or leave it as it is: you are on the branch {branch} in {workdir}; start from '
                 '/runs-data/validate-steps/validation.md.')
OUTER_RETRY_KICKOFF = ('An outer proposer of this cycle worked here before you and its commit was not accepted:\n{error}\n'
                       'Its commit is your HEAD in {workdir}, on the branch {branch}: put right what is named above '
                       'and `git commit --amend`.')
STATE_FILE = 'step.json'
KICKOFF = 'Do the task described in {task_file}. Your working directory is {workdir}.'
PROPOSER_KICKOFF = ('This step\'s tasks have ended. Improve the plugins as your system prompt describes: you are on the '
                    'branch {branch} in {workdir}; start from {step_dir}/digest.md.')
PROPOSER_RETRY_KICKOFF = ('A proposer of this step worked here before you and its work was not accepted; your system '
                          'prompt says why and what it left. Go on from it in {workdir}, on the branch {branch}.')
# the engine's safety net against a session that never ends (a session's own limit is its maxSteps)
TASK_HARD_MINUTES = {'headless': 720, 'web': 420}
PROPOSER_HARD_MINUTES = 360
VERIFY_HARD_MINUTES = 240
PROPOSER_ATTEMPTS = 2
REQUEST_POLL = 2.0

HOOK = '''#!/bin/sh
# Written by the engine: only refs/heads/{branch} is taken back from this clone, and a step is one commit on
# top of the commit in .git/ae-base (git commit --amend changes that one commit).
[ "$1" = prepared ] || exit 0
base=$(cat "$(git rev-parse --git-dir)/ae-base" 2>/dev/null)
while read -r old new ref; do
  case "$ref" in
    refs/heads/{branch})
      [ "$new" = 0000000000000000000000000000000000000000 ] && {{ echo "refused: the branch {branch} is the one the engine takes back; it cannot be deleted." >&2; exit 1; }}
      [ -z "$base" ] && continue
      [ "$new" = "$base" ] && continue
      parent=$(git rev-parse --verify --quiet "$new^1" 2>/dev/null)
      if [ "$parent" != "$base" ] || [ -n "$(git rev-parse --verify --quiet "$new^2" 2>/dev/null)" ]; then
        echo "refused: a step is one commit on top of $base. Change your commit with: git commit --amend" >&2; exit 1
      fi ;;
  esac
done
'''


PRE_COMMIT = '''#!/bin/sh
# Written by the engine: the rules of the engine's gate (ae-check), before a commit is made. The gate itself decides
# when the session has ended.
unset GIT_DIR GIT_INDEX_FILE GIT_WORK_TREE GIT_PREFIX
out=$(/opt/ae/bin/ae-check 2>&1)
[ $? -eq 1 ] || exit 0
echo "refused: the engine's gate would not take this commit. Put right what ae-check names, then commit:" >&2
printf '%s\\n' "$out" >&2
exit 1
'''


@dataclass
class TaskRef:
    task_id: str
    task_hash: str


@dataclass
class StepSpec:
    run_id: str
    idx: str                        # 3 | v2-1 | c1-2: an evolve or evaluate step's directory is step-<idx>
    kind: str                       # evolve | validate | evaluate
    ckpt: str                       # evolve: the cycle branch's tip; else the checkpoint validated or evaluated
    tasks: list[TaskRef]
    branch: str | None = None       # evolve: run-<i>_cycle-<k>
    cycle: int = 0                  # evolve, validate: the cycle
    cycle_steps: int = 0            # evolve: the steps of a cycle
    cycle_start: str = ''           # evolve: the commit its cycle began at
    earlier: list | None = None     # evolve: the earlier steps of its cycle: [{step, reward}]
    dir: Path | None = None         # validate: runs-data/validate-steps/<run>/cycle-<k>/step-<n>
    model: str = ''                 # evaluate: the task sessions' model where it is not the process's (ae/run.py)


@dataclass
class Job:
    """A task of the step: task-<i> of it, done by the cluster user of the same name."""
    i: int
    ref: TaskRef
    kind: str                       # where the task is: evolve | evaluate
    root: Path                      # the task's directory
    dir: Path                       # <step-dir>/task-<i>
    engine: dict                    # its task.engine.yml
    user: str = ''
    net: str = ''                   # the network slot it is done on (net-<s>)

    @property
    def name(self) -> str:
        return f'task-{self.i}'


class Step:
    def __init__(self, proc: Process, cluster: Cluster, spec: StepSpec, breaks=None):
        self.p, self.c, self.s = proc, cluster, spec
        self.breaks = breaks                    # ae/run.py's Breaks, or None
        self.kind = spec.kind
        self.evolve = spec.kind == 'evolve'
        self.dir = spec.dir or (proc.evolve_steps if self.evolve else proc.evaluate_steps) / spec.run_id / f'step-{spec.idx}'
        self.label = f'{spec.run_id}/step-{spec.idx}'
        # what the plugin services and a task's own services are told the step is: a validation is an evaluation
        # to them
        self.told = {'AE_STEP_KIND': 'evolve' if self.evolve else 'evaluate'}
        self.view_base: str | None = None       # evolve: the view of spec.ckpt that the proposer starts from
        self.state: dict = {}
        self.ran: set[str] = set()              # the phases this attempt ran (the others it found on disk)
        self.jobs: list[Job] = []
        self.service_problems: dict = {}
        self._abort = threading.Event()
        self._lock = threading.Lock()

    def model_of_tasks(self) -> models.Model:
        """The model of the step's task sessions: the process's, or the one its run was given for them (an evaluation
        of a checkpoint with another model: ae/run.py)."""
        return models.resolve(self.s.model) if self.s.model else self.p.model('task')

    # ------------------------------------------------------------------ paths
    def inside(self, host_path: Path) -> str:
        """A host path under the process's runs-data, as the boxes and the services have it."""
        return '/runs-data/' + str(Path(host_path).relative_to(self.p.runs))

    # ------------------------------------------------------------------ the step's state
    def _fresh_state(self) -> dict:
        return {'run': self.s.run_id, 'step': self.s.idx, 'kind': self.kind, 'ckpt': self.s.ckpt,
                'tasks': [[t.task_id, t.task_hash] for t in self.s.tasks], 'started_at': utcnow(), 'phases': {}}

    def _load_state(self) -> dict | None:
        """What an earlier attempt at this step left, when the step can go on from it: the same checkpoint and the
        same tasks. None: the step starts from its beginning."""
        st = read_json(self.dir / STATE_FILE)
        if not isinstance(st, dict) or not isinstance(st.get('phases'), dict):
            return None
        if st.get('ckpt') != self.s.ckpt or st.get('tasks') != [[t.task_id, t.task_hash] for t in self.s.tasks]:
            return None
        return st

    def _phase_done(self, phase: str, data: dict, t0: float) -> None:
        self.state['phases'][phase] = {**data, 'seconds': round(time.time() - t0, 1), 'ended_at': utcnow()}
        write_json(self.dir / STATE_FILE, self.state)
        self.ran.add(phase)

    def _take_back(self, why: str) -> None:
        """The step's commit does not count any more: the compare branch returns to where the step began."""
        s = self.s
        tip = gitx.rev(self.p.plugins, f'refs/heads/{s.branch}')
        if tip and tip != s.ckpt:
            gitx.set_branch(self.p.plugins, s.branch, s.ckpt)
            log(f'step-{s.idx}: {why}: {s.branch} is back at {s.ckpt[:12]} (from {tip[:12]})')
            gitx.checkout(self.p.plugins, s.branch)
            gitx.forget_unreachable(self.p.plugins)         # the repository holds the commits that count

    def _drop_taken(self, names: list[str] | None = None, forget: bool = False) -> None:
        """The blobs this step's propose phase brought into the store (state: blobs_taken) stay when a commit links
        to them; the others leave the store. `forget`: the phase begins anew, with an empty list."""
        self.p.drop_blobs(self.state.get('blobs_taken') or [] if names is None else names)
        if forget and self.state.get('blobs_taken'):
            self.state['blobs_taken'] = []
            write_json(self.dir / STATE_FILE, self.state)

    def _put_aside(self, d: Path, why: str, quiet: bool = False) -> bool:
        if d.exists():
            dest = free_name(self.dir / 'unfinished' / f'{stamp()}-{d.name}')
            dest.parent.mkdir(parents=True, exist_ok=True)
            d.rename(dest)
            if not quiet:
                log(f'step-{self.s.idx}: {why}: {d.name} is put aside (unfinished/{dest.name})')
            return True
        return False

    def _keep_done(self) -> dict[int, dict]:
        """The tasks phase goes on after an attempt that did not end it. A task that attempt finished is kept as it
        is: its engine/meta.json (written last, after its verify_last and its cleanup) is complete and of this task,
        and its session did not end on a failure of the infrastructure. Every other task's directory is put aside
        (unfinished/), and the task is done again. Returns {i: meta} of the tasks kept."""
        kept: dict[int, dict] = {}
        again: list[str] = []
        for job in self.jobs:
            m = read_json(job.dir / 'engine/meta.json')
            if (isinstance(m, dict) and m.get('ended_at') and not m.get('infra_error')
                    and (m.get('task_id'), m.get('task_hash')) == (job.ref.task_id, job.ref.task_hash)):
                kept[job.i] = m
            else:
                again.append(job.name)
                self._put_aside(job.dir, 'its task had not ended', quiet=True)
        self.state.setdefault('resumed', []).append({'at': utcnow(), 'kept': [f'task-{i}' for i in sorted(kept)],
                                                     'again': again})
        write_json(self.dir / STATE_FILE, self.state)
        log(f'step-{self.s.idx}: its tasks go on: {len(kept)} of {len(self.jobs)} done before are kept; '
            f'{len(again)} done again' + (f' ({", ".join(again[:10])}{" ..." if len(again) > 10 else ""}; what they '
                                          'had begun is put aside in unfinished/)' if again else ''))
        return kept

    # ------------------------------------------------------------------ main
    def run(self) -> dict:
        s = self.s
        old = read_json(self.dir / STATE_FILE)
        taken = (old.get('blobs_taken') if isinstance(old, dict) else None) or []      # (of an attempt that is given up)
        earlier = self._load_state()
        resume = False                              # its tasks phase goes on, task by task
        if earlier is None:
            if self.dir.exists():
                old = free_name(self.dir.with_name(f'{self.dir.name}.unfinished-{stamp()}'))
                self.dir.rename(old)
                log(f'step-{s.idx} has an earlier attempt on other tasks or another checkpoint: moved to {old.name}')
            self.dir.mkdir(parents=True)
            self.state = self._fresh_state()
            write_json(self.dir / STATE_FILE, self.state)       # (a step stopped in its tasks goes on from it)
            if self.evolve:
                self._take_back('the step starts again')
                self._drop_taken(taken)
        else:
            self.state = earlier
            resume = 'tasks' not in self.state['phases']
            if not resume:
                log(f'step-{s.idx}: goes on after its phase(s) {", ".join(ph for ph in PHASES if ph in self.state["phases"])}')
            if self.evolve and 'propose' not in self.state['phases']:
                self._put_aside(self.dir / 'proposer', 'its propose phase had not ended')
                self._take_back('its propose phase had not ended')
                self._drop_taken(forget=True)
        phases = self.state['phases']
        try:
            self._prepare()
            if 'tasks' not in phases:
                t0 = time.time()
                kept = self._keep_done() if resume else {}
                self._services()
                results = self._run_tasks(kept)
                self._digest(results)
                self._phase_done('tasks', {'results': results, 'services': self.service_problems,
                                           'reward': reward(results)}, t0)
                if self.evolve and self.breaks is not None:
                    self.breaks.at(s.idx, 'tasks')          # (raises when the run stops here)
            if self.evolve and 'propose' not in phases:
                t0 = time.time()
                if 'tasks' not in self.ran:                 # the tasks ran in an earlier attempt: the cluster is new
                    self._services()
                self._phase_done('propose', {'result': self._propose()}, t0)
        finally:
            self._finish()
        res: dict = {'idx': s.idx, 'status': 'done', 'tasks': [t.task_id for t in s.tasks],
                     'results': phases['tasks']['results'], 'reward': phases['tasks'].get('reward'),
                     'started_at': self.state['started_at'], 'ended_at': utcnow()}
        if phases['tasks'].get('services'):
            res['services'] = phases['tasks']['services']
        if self.evolve:
            pr = phases['propose']['result']
            res.update({'branch': s.branch, 'commit_before': s.ckpt, 'commit_after': pr.get('commit') or s.ckpt,
                        'proposer': {k: pr.get(k) for k in ('status', 'attempts', 'error', 'requests') if pr.get(k)}})
        else:
            res['commit'] = s.ckpt
        return res

    def _prepare(self) -> None:
        """What the step needs on the host: its tasks' settings, the static session plugin's defaults, the tree."""
        s, p = self.s, self.p
        session = self.c.static_dir / aerules.SESSION_STATIC
        if not session.is_dir():
            raise AeError(f'the run has no static plugin `{aerules.SESSION_STATIC}`')
        self.defaults = dshcfg.session_defaults(session)
        self.tree = self.c.checkout(s.ckpt)
        self.tree_links_blobs = bool(aerules.tree_blob_links(self.tree))   # (a task session sees the store only then)
        if self.evolve:
            gitx.checkout(p.plugins, s.branch)              # what a proposer reads at /plugins is the checkpoint
        self.jobs = []
        for i, ref in enumerate(s.tasks, 1):
            kind, root = p.task_path(ref.task_id)
            self.jobs.append(Job(i=i, ref=ref, kind=kind, root=root, dir=self.dir / f'task-{i}',
                                 engine=taskconf.read_engine(root)))
        self.task_model = self.model_of_tasks()

    def _services(self) -> None:
        """The plugin services of the step: those of its checkpoint, each started clean."""
        changes = self.c.sync_services(self.s.ckpt, self.kind)
        self.c.clear_view()
        failed = self.c.deploy_services(self.told)
        self.service_problems = {**changes['broken'], **failed}

    def service_list(self) -> list[dict]:
        """The plugin services that run, as a session is told of them."""
        return [{'name': sid, 'plugin': sid.rsplit('_', 1)[0]} for sid in sorted(self.c.services)]

    # ------------------------------------------------------------------ phase: tasks
    def _run_tasks(self, kept: dict[int, dict] | None = None) -> list[dict]:
        """The step's tasks but those `kept` from an earlier attempt, as many at a time as the cluster has network
        slots. The i-th task is done by the user task-<i>; it takes a slot that is free and gives it back when it has
        ended (ae/cluster.py). Returns the results of all the step's tasks, in their order."""
        results: dict[int, dict] = dict(kept or {})
        todo = [j for j in self.jobs if j.i not in results]
        free = self.c.slots()                       # every slot is free when a step's tasks begin
        limit = max(1, min(len(free), len(todo)))
        if len(todo) > limit:
            log(f'step-{self.s.idx}: {len(todo)} tasks, {limit} at a time')
        running: dict[cf.Future, Job] = {}
        last = time.time()
        ex = cf.ThreadPoolExecutor(limit)
        try:
            while todo or running:
                while todo and free:
                    job = todo.pop(0)
                    job.user = task_user(job.i)             # the i-th task of a step is done by task-<i>
                    job.net = free.pop(0)                   # on a slot that is free
                    running[ex.submit(self._task, job)] = job
                done, _ = cf.wait(list(running), timeout=5, return_when=cf.FIRST_COMPLETED)
                for fut in done:
                    job = running.pop(fut)
                    free.append(job.net)                    # (the task gave it back: _task has ended)
                    results[job.i] = fut.result()           # what a task raised stops the step
                if time.time() - last > 300:
                    log(f'step-{self.s.idx}: {len(results)}/{len(self.jobs)} task(s) done; running '
                        + ', '.join(f'{j.name} ({j.net})' for j in sorted(running.values(), key=lambda j: j.i)))
                    last = time.time()
        except BaseException:
            self._abort.set()                               # the sessions that still run are not waited for
            for fut in running:
                fut.cancel()
            raise
        finally:
            ex.shutdown(wait=True)
        out = [results[j.i] for j in self.jobs]
        if out and all(r.get('steps', 0) == 0 and r.get('exit_code') not in (0, None) for r in out):
            raise AeError(f'step-{self.s.idx}: no session took a single model step: the setup is wrong, not the '
                          f'tasks. The first session\'s output:\n{out[0].get("stderr_tail", "")}')
        return out

    def _task_dirs(self, job: Job) -> None:
        d, uid = job.dir, uid_of(job.user)
        for sub, owner, mode in (('', 0, 0o755), ('workdir', uid, 0o700), ('dsh_home', uid, 0o755), ('engine', 0, 0o755),
                                 ('verify_last', 0, 0o755), ('services', 0, 0o755)):
            (d / sub).mkdir(parents=True, exist_ok=True)
            os.chown(d / sub, owner, owner)
            (d / sub).chmod(mode)

    def _task_binds(self, job: Job) -> list[list[str]]:
        """A task session's view: the checkpoint as /plugins (no history, no strategy of the step proposers), the
        blob store at /plugins/blobs when the checkpoint's plugins link to a blob (a library that links none, the
        empty one, has no blobs/: r3 grills G64), the static plugins installed for it (not the proposer's), its task's
        files as /task, and its own working directory and dsh home at their real places under /runs-data."""
        d = job.dir
        statics = [[str(self.c.static_dir / n), f'/static-plugins/{n}', 'ro'] for n in sorted(self.c.statics)
                   if n not in aerules.PROPOSER_STATIC]           # (the proposer's are not in it: r2 grills G44)
        blobs = [[str(self.p.blobs), f'/plugins/{aerules.BLOBS}', 'ro']] if getattr(self, 'tree_links_blobs', True) else []
        return [[str(self.tree), '/plugins', 'ro'], *blobs,
                *statics, [str(job.root / 'task'), '/task', 'ro'],
                [str(d / 'workdir'), self.inside(d / 'workdir'), 'rw'], [str(d / 'dsh_home'), self.inside(d / 'dsh_home'), 'rw'],
                [str(d / 'engine'), self.inside(d / 'engine'), 'ro']]

    def _task(self, job: Job) -> dict:
        """One task of the step, by the user it was given."""
        s, c, d = self.s, self.c, job.dir
        if self._abort.is_set():
            raise AeError(f'{job.name}: the step was stopped before it started')
        t0 = time.time()
        self._task_dirs(job)
        meta: dict = {'task': job.name, 'task_id': job.ref.task_id, 'task_hash': job.ref.task_hash, 'user': job.user,
                      'slot': job.net, 'dir': self.inside(d), 'ckpt': s.ckpt, 'started_at': utcnow()}
        names: dict[str, str] = {}
        try:
            names, broken = c.start_task_services(job.user, job.net, job.root, d / 'services', self.told)
            if broken:
                # without its own services the task is not the task: no session, and its place is a failure of the
                # infrastructure (an evaluation is made again; in an evolve step it counts 0, `x` in the history)
                meta['service_problems'] = broken
                meta['infra_error'] = task_service_failure(broken)
                log(f'{job.name} ({job.ref.task_id}): its own services did not start, so its session does not either: '
                    f'{json.dumps(broken)[:600]}')
            else:
                c.add_view([d / 'workdir'])
                docker = 'docker' in job.engine['allow']
                with c.box(job.user, job.user, self._task_binds(job), net=job.net, extra_hosts=names, docker=docker) as box:
                    meta.update(self._task_session(job, box, sorted(names)))
                run(['chmod', '-R', 'a+rX', str(d / 'workdir'), str(d / 'dsh_home')], check=False)
                c.drop_view([d / 'workdir'])
                meta.update(self._verify(job, names))
                meta['environment_reward'] = environment_reward(d / 'verify_last')
        finally:
            try:
                c.drop_view([d / 'workdir'])
                c.stop_task_services(job.user)
                if not self._abort.is_set():
                    c.clean_services([uid_of(job.user)])
                c.vacate(job.net, job.name)                 # the slot is given back with nothing of this task in it
            except Exception as e:  # noqa: BLE001
                log(f'{job.name}: cleaning up after it: {e}')
        meta.update({'seconds': round(time.time() - t0, 1), 'ended_at': utcnow()})
        write_json(d / 'engine/meta.json', meta)
        log(f'{job.name} ({job.ref.task_id}) by {job.user} on {job.net}: session exit {meta.get("exit_code")}, {meta.get("steps", 0)} '
            f'step(s), verify_last exit {meta.get("verify_exit_code")}'
            + (f'; infrastructure failure: {meta["infra_error"]}' if meta.get('infra_error') else ''))
        return meta

    def _profile(self, box: Box, role: str, home: str, base: str, owner: str) -> None:
        """A role's dsh profile in a dsh home, made by root in the session's own view; the home is the session
        user's, its profiles/ root's (a session cannot change its plugins)."""
        r = box.run(['/opt/ae/bin/ae-profile', role, role, '--base', base], env={'DSH_HOME': home}, check=False, timeout=1800)
        if r.returncode != 0:
            raise AeError(f'the {role} profile cannot be made on {self.s.ckpt[:12]}:\n{((r.stdout or "") + (r.stderr or ""))[-3000:]}')
        uid = uid_of(owner)
        # (dsh rewrites the profile's root file at every start: that one file is the session user's; pnpm's store
        # of the installation is not needed again)
        box.run(['sh', '-c', f'rm -rf {home}/.pnpm-store && mkdir -p {home}/sessions {home}/logs {home}/storages && '
                             f'chown -R {uid}:{uid} {home} && '
                             f'chown -R 0:0 {home}/profiles && chmod -R a+rX,go-w {home}/profiles && '
                             f'chown {uid}:{uid} {home}/profiles/{role}/cordis.yml'])

    def _persona(self, role: str) -> str:
        """The line a role's system prompt opens with: static_ae-session's <role>/persona.txt."""
        f = self.c.static_dir / aerules.SESSION_STATIC / role / 'persona.txt'
        try:
            return ' '.join(f.read_text().split())
        except OSError:
            raise AeError(f'the static plugin `{aerules.SESSION_STATIC}` has no {role}/persona.txt')

    def _task_session(self, job: Job, box: Box, own_services: list[str]) -> dict:
        s, d, eng = self.s, job.dir, job.engine
        workdir, home = self.inside(d / 'workdir'), self.inside(d / 'dsh_home')
        self._profile(box, 'task', home, eng['profile'], job.user)
        installed = aerules.profile_plugins('task', self.tree, self.c.static_dir)
        configs, warnings = taskconf.read_patch(job.root, taskconf.plugin_rows(installed))
        for w in warnings:
            log(f'{job.name} ({job.ref.task_id}): {w}')
        facts = {'user': job.user, 'home': f'/home/{job.user}', 'workdir': workdir, 'dsh_home': home, 'task_dir': '/task',
                 'task_file': '/task/TASK.md', 'allow': eng['allow'], 'native_tools': eng['native_tools'],
                 'services': self.service_list(), 'task_services': own_services}
        session = dshcfg.session_config(self.defaults, 'task', facts, configs.pop(taskconf.SESSION_ROW, None), eng['profile'])
        write_text(d / 'engine/task.runtime.patch.yml', dshcfg.patch(
            model=self.task_model, workspace=workdir, native_tools=eng['native_tools'], session=session, rows=configs,
            persona=self._persona('task')))
        kickoff = KICKOFF.format(task_file='/task/TASK.md', workdir=workdir)
        write_text(d / 'engine/kickoff.txt', kickoff + '\n')
        if 'docker' in eng['allow']:
            box.start_docker()
        patch = self.inside(d / 'engine/task.runtime.patch.yml')
        tick = None
        if eng['profile'] == 'web':
            # a person does the task with the session, in a browser: the session's port is published on the host's
            # loopback (its slot's port); dsh prints its address with the token that opens it
            holder = self.c.holders[job.net]
            at = f'127.0.0.1:{holder.web_port}'
            cmd = ['dsh', '--profile', 'task', '--patch', patch, '--host', holder.egress, '--port', '3080', '--no-open',
                   '--public-url', f'http://{at}/', '--trusted-host', at, '--trusted-host', f'localhost:{holder.web_port}']
            told: list[str] = []

            def tick() -> None:
                if told:
                    return
                m = re.search(r'^dsh web: (\S+)', _tail(d / 'engine/session.stdout', 4000), re.M)
                if m:
                    told.append(m.group(1))
                    log(f'{job.name} ({job.ref.task_id}): a web session waits for a person at {m.group(1)} (this host\'s '
                        'loopback: forward the port to open it elsewhere); `/finish` there ends it')
                    notify.send(self.p.raw, f'[auto-evolving] {self.p.id} {self.label}: {job.name} is a web session and '
                                'waits for a person; its address is in the run\'s log.')
        else:
            cmd = ['dsh', '--profile', 'task', '--patch', patch, kickoff]
        env = {'DSH_HOME': home, 'PATH': BOX_PATH, self.task_model.key_env: self.task_model.key}
        code = self._session(box, cmd, user=job.user, cwd=workdir, masks=taskconf.masks(eng['allow']), env=env,
                             out=d / 'engine', minutes=TASK_HARD_MINUTES[eng['profile']], what=job.name, tick=tick)
        facts_ = digest.session_facts(d / 'dsh_home')
        kills = box.oom_kills()
        infra = facts_.get('infra_error')
        if kills and code in (137, -9):
            infra = f'OUT_OF_MEMORY: the host ran out of memory and the kernel killed the session ({kills} process(es))'
        return {'exit_code': code, 'steps': facts_.get('steps', 0), 'infra_error': infra, 'warnings': warnings,
                **({'oom_kills': kills} if kills else {}),
                **({'stderr_tail': _tail(d / 'engine/session.stderr')} if code != 0 else {})}

    def _session(self, box: Box, cmd: list[str], *, user: str, cwd: str, masks: list[str], env: dict, out: Path,
                 minutes: float, what: str, tick=None) -> int:
        """Run a session in its box and wait for it; its output goes to <out>/session.{stdout,stderr}. Returns its
        exit code (124: the engine's time limit). `tick`: called every few seconds while it runs."""
        deadline = time.time() + minutes * 60
        with open(out / 'session.stdout', 'ab') as so, open(out / 'session.stderr', 'ab') as se:
            proc = box.popen(cmd, user=user, cwd=cwd, masks=masks, env=env, stdout=so, stderr=se)
            try:
                while True:
                    try:
                        return proc.wait(timeout=REQUEST_POLL)
                    except subprocess.TimeoutExpired:
                        pass
                    if tick is not None:
                        tick()
                    if self._abort.is_set():
                        raise AeError(f'{what}: the step was stopped while its session ran')
                    if time.time() > deadline:
                        log(f'{what}: its session ran into the engine\'s time limit ({minutes:g} min); stopped')
                        return 124
                    if not box.alive():
                        raise AeError(f'{what}: its box ended while its session ran')
            finally:
                if proc.poll() is None:
                    proc.kill()

    def _verify(self, job: Job, names: dict[str, str]) -> dict:
        """verify_last, as root, in a box that holds this task (its verify/ too) and this task's step directory, at
        the paths the session had, and nothing else but the raw resources the task declares for it: a link the
        session left in its working directory leads nowhere but here. It is in the task's slot, where the task's own
        services are. A task that names a judge gets it in verify_last's environment (ae/models.py)."""
        d = job.dir
        script = job.root / 'verify' / 'verify_last.sh'
        if not script.is_file():
            write_text(d / 'engine/verify_last.log', 'the task has no verify/verify_last.sh\n')
            return {'verify_exit_code': 127}
        binds = [[str(job.root / 'task'), '/task', 'ro'], [str(job.root / 'verify'), '/verify', 'ro'],
                 [str(d), self.inside(d), 'rw']] + self._verify_raw(job)
        env = {'AE_TASK': '/task', 'AE_VERIFY': '/verify', 'AE_WORKDIR': self.inside(d / 'workdir'),
               'AE_DSH_HOME': self.inside(d / 'dsh_home'), 'AE_VERIFY_LAST': self.inside(d / 'verify_last'),
               'AE_SERVICES_OUT': self.inside(d / 'services'), 'AE_TASK_ID': job.ref.task_id, 'PATH': ENGINE_PATH}
        if job.engine['judge']:
            env.update(models.judge_env(job.engine['judge']))       # (its key: in the environment, never an argument)
        t0 = time.time()
        with self.c.box(f'{job.user}-verify', job.user, binds, net=job.net, extra_hosts=names, root_key=True) as box:
            try:
                r = box.run(['sh', 'verify_last.sh'], cwd='/verify', env=env, check=False, timeout=VERIFY_HARD_MINUTES * 60)
                code, text = r.returncode, (r.stdout or '') + '\n--- stderr ---\n' + (r.stderr or '')
            except AeError as e:
                code, text = 124, f'{e}\n'
        write_text(d / 'engine/verify_last.log', text)
        return {'verify_exit_code': code, 'verify_seconds': round(time.time() - t0, 1)}

    def _verify_raw(self, job: Job) -> list[list[str]]:
        """The raw resources the task's verify_last reads (task.engine.yml verify_raw_resources), as binds: each
        one's files (of its current get) at /raw_resources/<id>/, read-only, as in a plugin's service. The run began
        only with all of them usable; one that is not usable any more (the person changed index.json since) stops the
        run here, for a verification without it would give a wrong reward. The same command goes on once it is."""
        binds = []
        for rid in job.engine['verify_raw_resources']:
            files = rawres.files_dir(self.p.raw, rid)
            if files is None:
                raise AeError(f'{job.name} ({job.ref.task_id}): its verify_last reads the raw resource {rid}, which is '
                              'not usable now: the run stops; the same command goes on once it is usable again')
            binds.append([str(files), f'/raw_resources/{rid}', 'ro'])
        return binds

    def _digest(self, results: list[dict]) -> None:
        entries = [digest.task_entry(j.name, j.ref.task_id, j.dir, r) for j, r in zip(self.jobs, results)]
        digest.write_digest(self.dir, {'run': self.s.run_id, 'step': f'step-{self.s.idx}', 'kind': self.kind,
                                       'commit': self.s.ckpt}, entries, digest.skills_available(self.tree),
                            self.service_problems)

    # ------------------------------------------------------------------ phase: propose
    def cycle_steps(self) -> list[str]:
        """step-<j>, ... of this step's cycle, up to this step."""
        s = self.s
        return [f'step-{j}' for j in range((s.cycle - 1) * s.cycle_steps + 1, int(s.idx) + 1)]

    def _hidden(self, path: str) -> bool:
        return aerules.hidden_from_step_proposer(path, self.s.run_id, self.cycle_steps())

    @staticmethod
    def _is_record(path: str) -> bool:
        return bool(aerules.RECORD.match(path))

    def _proposer_view(self, pd: Path) -> None:
        """What a step proposer has of the process beyond its own step: the view of the plugins repository that it
        reads as /plugins and clones (pd/view), the strategy it works by (pd/strategy), and the history of its
        cycle's steps (pd/engine/history.*)."""
        s, p = self.s, self.p
        views = gitx.make_view(p.plugins, s.cycle_start, s.ckpt, self._hidden, self._is_record, VIEW_ROOT_MESSAGE)
        self.view_base = views[s.ckpt]
        gitx.git(p.plugins, 'update-ref', self._view_ref(), self.view_base)     # (kept while the proposer works)
        gitx.view_repo(p.plugins, self.view_base, s.branch, pd / 'view')
        (pd / 'view' / aerules.BLOBS).mkdir(exist_ok=True)
        run(['chmod', '-R', 'a+rX', str(pd / 'view')], check=False)
        prompts = pd / 'strategy' / 'evolve-proposer' / 'prompts'
        shutil.rmtree(pd / 'strategy', ignore_errors=True)
        prompts.mkdir(parents=True)
        for path, _mode, _sha, _size in gitx.listing(p.plugins, s.ckpt):
            if path.startswith(aerules.STRATEGY_PROMPTS + '/') and path.endswith('.md') and path.count('/') == 3:
                write_text(prompts / path.rsplit('/', 1)[1], gitx.show(p.plugins, s.ckpt, path))
        digest.build_history(p, s.run_id, self.cycle_steps(), pd / 'engine')

    def _view_ref(self) -> str:
        return f'refs/ae-view/{self.s.run_id}-step-{self.s.idx}'

    def _proposer_binds(self, pd: Path) -> list[list[str]]:
        """The step proposer's view: the plugins as its view of the repository (its cycle's commits, without the
        strategy and without earlier cycles' records), the raw resources, every evolve task, the evolve steps of its
        cycle and their history, the strategy where its prompt reads it, all read-only; its own working directory,
        dsh home and requests. Nothing of a validation, of the outer proposer or of an earlier cycle."""
        p, s = self.p, self.s
        steps = [[str(self.dir.parent / n), f'/runs-data/evolve-steps/{s.run_id}/{n}', 'ro'] for n in self.cycle_steps()]
        return [[str(pd / 'view'), '/plugins', 'ro'], [str(p.blobs), f'/plugins/{aerules.BLOBS}', 'ro'],
                [str(p.raw), '/raw_resources', 'ro'], [str(p.blobs), '/opt/ae-blobs', 'ro'],
                [str(pd / 'strategy'), STRATEGY_IN_BOX, 'ro'],
                [str(self.c.static_dir), '/static-plugins', 'ro'], [str(p.task_dir('evolve')), '/tasks/evolve-tasks', 'ro'],
                *steps,
                *([str(pd / 'engine' / f'history.{x}'), f'/runs-data/evolve-steps/history.{x}', 'ro'] for x in ('md', 'json')),
                [str(pd / 'workdir'), self.inside(pd / 'workdir'), 'rw'], [str(pd / 'dsh_home'), self.inside(pd / 'dsh_home'), 'rw'],
                [str(pd / 'requests'), self.inside(pd / 'requests'), 'rw']]

    def _propose(self) -> dict:
        s, p, c = self.s, self.p, self.c
        pd = self.dir / 'proposer'
        uid = uid_of(PROPOSER)
        for sub, owner, mode in (('', 0, 0o755), ('workdir', uid, 0o755), ('dsh_home', uid, 0o755), ('engine', 0, 0o755),
                                 ('requests', uid, 0o755)):
            (pd / sub).mkdir(parents=True, exist_ok=True)
            os.chown(pd / sub, owner, owner)
            (pd / sub).chmod(mode)
        self._proposer_view(pd)
        model = p.model('proposer')
        clone = pd / 'workdir'
        c.add_view([clone])                 # the plugin services see its working directory, as they see a task's
        res: dict = {'status': 'no commit', 'attempts': 0, 'commit': None}
        self._handled: set[str] = set()
        self._requests: list[dict] = []
        failed: dict | None = None
        try:
            with c.box(PROPOSER, PROPOSER, self._proposer_binds(pd), net=PROPOSER, docker=True, keep_docker=True,
                       hosts_writable=True) as box:
                self._clone(box, clone)
                self._profile(box, 'proposer', self.inside(pd / 'dsh_home'), 'headless', PROPOSER)
                box.start_docker()
                for attempt in range(1, PROPOSER_ATTEMPTS + 1):
                    res = self._proposer_session(box, pd, model, attempt, failed)
                    res['attempts'] = attempt
                    if res['status'] == 'committed' or attempt == PROPOSER_ATTEMPTS:
                        break
                    failed = res
                    write_text(pd / f'engine/error-{attempt}.txt', (res.get('error') or res['status']) + '\n')
                    log(f'step-{s.idx}: the proposer left nothing the engine can take ({res["status"]}); one more '
                        'proposer goes on in the same clone')
        finally:
            c.drop_view([clone])
            run(['chmod', '-R', 'a+rX', str(pd / 'dsh_home'), str(pd / 'requests')], check=False)
            gitx.git(p.plugins, 'update-ref', '-d', self._view_ref(), check=False)
        if self._requests:
            res['requests'] = self._requests
        self._drop_taken()                  # (the blobs of a commit the gate refused, when the commit taken does not link them)
        gitx.forget_unreachable(p.plugins)  # (the view's commits and what was fetched from the clone: the repository holds the commits that count)
        if res['status'] == 'committed':
            shutil.rmtree(clone, ignore_errors=True)        # its commit is in the repository
            run(['rm', '-rf', '--one-file-system', str(clone)], check=False)
            log(f'step-{s.idx}: the proposer committed {res["commit"][:12]}; {s.branch} moves to it')
        else:
            run(['chmod', '-R', 'a+rX', str(clone)], check=False)
            log(f'step-{s.idx}: no evolution in this step ({res["status"]}'
                + (f': {res["error"].splitlines()[0][:300]}' if res.get('error') else '') + ')')
        return res

    def _clone(self, box: Box, clone: Path) -> None:
        """The proposer's clone of /plugins (its view of the repository) in its working directory, on the cycle's
        branch, with the hooks that keep a step to one commit and check a commit as the gate will, and the blobs its
        plugins link to resolvable."""
        s = self.s
        inside = self.inside(clone)
        box.run(['git', 'clone', '-q', '--no-hardlinks', '/plugins', inside], user=PROPOSER)
        box.run(['git', 'checkout', '-q', '-B', s.branch, self.view_base], user=PROPOSER, cwd=inside)
        box.run(['sh', '-c', f'echo {self.view_base} > .git/ae-base && echo {s.run_id}/step-{s.idx} > .git/ae-run-step && '
                             f'echo proposer > .git/ae-role && mkdir -p {aerules.BLOBS}'], user=PROPOSER, cwd=inside)
        for name, text in (('reference-transaction', HOOK.format(branch=s.branch)), ('pre-commit', PRE_COMMIT)):
            hook = clone / '.git/hooks' / name
            write_text(hook, text, 0o755)
            os.chown(hook, uid_of(PROPOSER), uid_of(PROPOSER))
        box.run(['/opt/ae/bin/ae-blob', 'sync'], user=PROPOSER, cwd=inside, env={'AE_WORKDIR': inside}, check=False)

    def _proposer_facts(self, pd: Path, attempt: int, failed: dict | None) -> dict:
        s = self.s
        phases = self.state['phases']
        return {'user': PROPOSER, 'process': self.p.id, 'run': s.run_id, 'step': f'step-{s.idx}', 'branch': s.branch,
                'cycle_steps': s.cycle_steps,
                'commit_before': self.view_base, 'workdir': self.inside(pd / 'workdir'), 'dsh_home': self.inside(pd / 'dsh_home'),
                'requests': self.inside(pd / 'requests'), 'step_dir': self.inside(self.dir),
                'record': f'{aerules.EVOLUTIONS}/{s.run_id}/step-{s.idx}/{aerules.RECORD_NAME}',
                'tasks': [{'task': r['task'], 'task_id': r['task_id'], 'dir': r['dir']} for r in phases['tasks']['results']],
                'services': self.service_list(), 'attempt': attempt,
                'earlier': [{**e, 'dir': self.inside(self.dir.parent / e['step'])} for e in s.earlier or []],
                'reward': phases['tasks'].get('reward'),
                'failed': ({'status': failed['status'], 'error': (failed.get('error') or '')[:4000],
                            'committed': bool(failed.get('refused'))} if failed else None)}

    def _proposer_session(self, box: Box, pd: Path, model: models.Model, attempt: int, failed: dict | None) -> dict:
        """One proposer session, then what it left: its branch's commit, through the gate. Returns {status: committed
        | no commit | refused | failed, commit, error}."""
        s, p = self.s, self.p
        clone = pd / 'workdir'
        workdir, home = self.inside(clone), self.inside(pd / 'dsh_home')
        facts = self._proposer_facts(pd, attempt, failed)
        native = [g for g in taskconf.NATIVE_TOOL_GROUPS if g not in dshcfg.PROPOSER_NATIVE_OFF]
        session = dshcfg.session_config(self.defaults, 'proposer', facts)
        session['bundles'] = STRATEGY_IN_BOX
        box_engine = pd / 'engine'
        write_text(box_engine / 'proposer.runtime.patch.yml', dshcfg.patch(
            model=model, workspace=workdir, native_tools=native, session=session, persona=self._persona('proposer')))
        kickoff = (PROPOSER_RETRY_KICKOFF if failed else PROPOSER_KICKOFF).format(
            branch=s.branch, workdir=workdir, step_dir=self.inside(self.dir))
        write_text(box_engine / 'kickoff.txt', kickoff + '\n')
        env = {'DSH_HOME': home, 'PATH': ENGINE_PATH, model.key_env: model.key, **models.web_search_env(),
               'AE_ROLE': 'proposer', 'AE_WORKDIR': workdir, 'AE_BASE': self.view_base, 'AE_BRANCH': s.branch,
               'AE_RUN_STEP': f'{s.run_id}/step-{s.idx}',
               'AE_REQUESTS': self.inside(pd / 'requests'), 'AE_STEP_DIR': self.inside(self.dir)}
        cmd = ['dsh', '--profile', 'proposer', '--patch', self.inside(box_engine / 'proposer.runtime.patch.yml'), kickoff]
        code = None
        for go in (1, 2):
            head = gitx.rev(clone, 'HEAD')
            code = self._session(box, cmd, user=PROPOSER, cwd=workdir, masks=[], env=env, out=box_engine,
                                 minutes=PROPOSER_HARD_MINUTES, what=f'proposer (attempt {attempt})',
                                 tick=lambda: self._serve_requests(pd))
            self._serve_requests(pd)
            infra = digest.session_facts(pd / 'dsh_home').get('infra_error') if code != 0 else None
            if not infra and box.oom_kills() and code in (137, -9):
                infra = 'OUT_OF_MEMORY'
            # the infrastructure failed before this session committed anything: wait, and start it once more
            if go == 1 and infra and gitx.rev(clone, 'HEAD') == head:
                log(f'proposer: its session ended on an infrastructure failure ({infra}); starting it again in 3 minutes')
                time.sleep(180)
                continue
            break
        res: dict = {'status': 'no commit', 'commit': None, 'exit_code': code}
        try:
            tip = gitx.fetch_branch(p.plugins, clone, s.branch)
        except AeError as e:
            return {**res, 'status': 'failed', 'error': str(e)}
        if tip is None:
            return {**res, 'status': 'failed', 'error': f'the branch {s.branch} is gone from the clone'}
        if tip == self.view_base:
            return {**res, 'error': f'the session ended (exit {code}) without a commit on {s.branch}: nothing is taken '
                                    'from a working tree, only a commit'}
        # the commit is one of the view: checked for its shape there, then put onto the repository's own commit
        wrong = gate.shape(p.plugins, self.view_base, tip)
        real, problems = (None, [wrong]) if wrong else gitx.graft(p.plugins, s.ckpt, self.view_base, tip, self._hidden,
                                                                  self._is_record)
        if not problems:
            problems = self._take_blobs(real, clone) or gate.check(p, self.c, s.ckpt, real, f'{s.run_id}/step-{s.idx}')
        if problems:
            # nothing of a refused commit stays in the repository (it may hold what no checkpoint may hold: a key);
            # what it was is in the clone, and its list of files beside the reasons
            write_text(pd / f'engine/refused-{attempt}.txt', gitx.git(
                p.plugins, 'show', '--stat=200', '--format=commit %H%nparent %P%ndate   %cI%n%n    %s%n', tip, check=False) + '\n')
            gitx.forget_unreachable(p.plugins)
            return {**res, 'status': 'refused', 'refused': tip,
                    'error': f'the engine does not take the commit {tip[:12]} ({len(problems)} problem(s)):\n' + '\n'.join(problems)}
        gitx.set_branch(p.plugins, s.branch, real, s.ckpt)
        gitx.checkout(p.plugins, s.branch)
        return {**res, 'status': 'committed', 'commit': real}

    def _take_blobs(self, tip: str, clone: Path) -> list[str]:
        """The blobs the commit links to that the store lacks are new files of the clone's blobs/ (ae-blob add):
        taken into the store after checking that each is what its name says. Returns the problems."""
        problems = []
        for name in sorted(gitx.blob_links(self.p.plugins, tip)):
            if (self.p.blobs / name).exists():
                continue
            src = clone / aerules.BLOBS / name
            if src.is_symlink() or not src.exists():
                problems.append(f'blob {name}: your commit links to it and it is neither in the store nor in your '
                                f'{aerules.BLOBS}/ (`ae-blob add <file>` makes a file a blob)')
                continue
            self.state.setdefault('blobs_taken', []).append(name)       # (written down before it is copied)
            write_json(self.dir / STATE_FILE, self.state)
            try:
                self.p.take_blob(src, name)
            except AeError as e:
                problems.append(str(e))
        return problems

    def _serve_requests(self, pd: Path) -> None:
        """What the proposer's tools ask of the engine (requests/<n>.request.json -> <n>.result.json): a raw resource
        asked of a person is made at once, and the person is told."""
        rd = pd / 'requests'
        for f in sorted(rd.glob('*.request.json')):
            name = f.name[:-len('.request.json')]
            if name in self._handled or f.is_symlink():
                continue
            self._handled.add(name)
            try:
                req = json.loads(f.read_text())
                if not isinstance(req, dict) or req.get('kind') != 'raw_resource':
                    raise AeError('an unknown kind of request')
                made = rawres.request(self.p.raw, req.get('request') or {}, rd, by=self.label)
                r = req['request']
                notify.send(self.p.raw, f'[auto-evolving] {self.p.id} {self.label}: the proposer asks for the raw resource '
                            f'`{made["id"]}` ({r["title"].strip()}).\nSource: {r["source"].strip()}\nWhat to do: '
                            f'{self.p.dir}/{made["dir"]}/request_human.md')
                self._requests.append({'id': made['id'], 'get': made['get']})
                result = {'ok': True, **made}
                log(f'step-{self.s.idx}: the proposer asked for the raw resource {made["id"]} ({made["dir"]})')
            except (AeError, ValueError, OSError, KeyError, AttributeError) as e:
                result = {'ok': False, 'error': str(e)}
            write_json(rd / f'{name}.result.json', result)

    # ------------------------------------------------------------------ cleanup
    def _finish(self) -> None:
        for f, what in ((self.c.stop_task_services, 'stopping the tasks\' services'), (self.c.clear_view, 'clearing the services\' view')):
            try:
                f()
            except Exception as e:  # noqa: BLE001
                log(f'{what}: {e}')


@dataclass
class OuterSpec:
    run_id: str
    cycle: int
    ckpt: str                       # what the cycle's validation kept: the next cycle starts from it
    branch: str                     # the next cycle's branch, which starts there: the outer proposer's commit goes on it
    cycle_steps: int
    dir: Path                       # runs-data/validate-steps/<run>/cycle-<k>/outer
    facts: dict                     # the cycle: its branch, A, B, which was kept, its steps, the scores


class Outer(Step):
    """The outer proposer of a cycle: after the cycle's validation, one session that changes the step proposers'
    strategy (bundles/evolve-proposer/prompts) with one commit on the next cycle's branch, which starts at the
    checkpoint the validation kept. It sees what no step proposer sees: every cycle's evolve steps, the validate
    tasks and every validation, and the plugins repository with all its branches.

        <dir> = runs-data/validate-steps/<run>/cycle-<k>/outer
            outer.json                  what it ended as (written last: an outer that was killed is done again)
            workdir/                    its clone of the plugins; gone once its commit is in
            dsh_home/  engine/

    No commit: the strategy stays as it is. A commit the gate refuses (ae/gate.py check_outer): one more outer
    proposer goes on in the same clone with what was wrong; when that one's commit is refused too, the strategy stays
    as it is."""

    def __init__(self, proc: Process, cluster: Cluster, spec: OuterSpec):
        super().__init__(proc, cluster, StepSpec(run_id=spec.run_id, idx=f'cycle-{spec.cycle}-outer', kind='outer',
                                                 ckpt=spec.ckpt, tasks=[], branch=spec.branch, cycle=spec.cycle,
                                                 cycle_steps=spec.cycle_steps, dir=spec.dir))
        self.o = spec
        self.label = f'{spec.run_id}/cycle-{spec.cycle}/outer'

    def run(self) -> dict:
        o, p, c, d = self.o, self.p, self.c, self.dir
        done = read_json(d / OUTER_STATE)
        if isinstance(done, dict) and isinstance(done.get('result'), dict) and done.get('ckpt') == o.ckpt:
            return done['result']
        if d.exists():
            aside = free_name(d.with_name(f'{d.name}.unfinished-{stamp()}'))
            d.rename(aside)
            log(f'cycle {o.cycle}: its outer proposer had not ended: what it left is put aside ({aside.name})')
        self._take_back('the outer proposer starts again')
        uid = uid_of(PROPOSER)
        for sub, owner, mode in (('', 0, 0o755), ('workdir', uid, 0o755), ('dsh_home', uid, 0o755), ('engine', 0, 0o755)):
            (d / sub).mkdir(parents=True, exist_ok=True)
            os.chown(d / sub, owner, owner)
            (d / sub).chmod(mode)
        session = c.static_dir / aerules.SESSION_STATIC
        if not session.is_dir():
            raise AeError(f'the run has no static plugin `{aerules.SESSION_STATIC}`')
        self.defaults = dshcfg.session_defaults(session)
        gitx.checkout(p.plugins, o.branch)                  # what the outer proposer reads at /plugins is the checkpoint
        # The cluster's services are made those of that checkpoint, each started clean, whatever ran before: a run
        # that goes on here has a new cluster with none (and a session's model may be served by one of them). The
        # outer proposer is on the validation's side, so they are a validation's: what it leaves in one is gone
        # before a step proposer works again, since the next cycle's first step makes them all anew.
        c.sync_services(o.ckpt, 'validate')
        c.clear_view()
        c.deploy_services(self.told)
        model = p.model('outer')
        clone = d / 'workdir'
        res: dict = {'status': 'no commit', 'attempts': 0, 'commit': None}
        failed: dict | None = None
        try:
            with c.box('outer', PROPOSER, self._outer_binds(), net=PROPOSER) as box:
                self._outer_clone(box, clone)
                self._profile(box, 'outer', self.inside(d / 'dsh_home'), 'headless', PROPOSER)
                for attempt in range(1, PROPOSER_ATTEMPTS + 1):
                    res = self._outer_session(box, model, attempt, failed)
                    res['attempts'] = attempt
                    if res['status'] != 'refused' or attempt == PROPOSER_ATTEMPTS:
                        break
                    failed = res
                    write_text(d / f'engine/error-{attempt}.txt', (res.get('error') or res['status']) + '\n')
                    log(f'cycle {o.cycle}: the engine does not take the outer proposer\'s commit; one more outer '
                        'proposer goes on in the same clone')
        finally:
            run(['chmod', '-R', 'a+rX', str(d / 'dsh_home')], check=False)
        if res['status'] == 'committed':
            shutil.rmtree(clone, ignore_errors=True)        # its commit is in the repository
            run(['rm', '-rf', '--one-file-system', str(clone)], check=False)
            log(f'cycle {o.cycle}: the outer proposer committed {res["commit"][:12]}; {o.branch} starts with it')
        else:
            run(['chmod', '-R', 'a+rX', str(clone)], check=False)
            log(f'cycle {o.cycle}: the strategy stays as it is ({res["status"]}'
                + (f': {res["error"].splitlines()[0][:300]}' if res.get('error') else '') + ')')
        write_json(d / OUTER_STATE, {'ckpt': o.ckpt, 'branch': o.branch, 'ended_at': utcnow(), 'result': res})
        return res

    def _outer_binds(self) -> list[list[str]]:
        """The outer proposer's view: the plugins repository itself at the checkpoint the next cycle starts from
        (every branch, the strategy and its records), the evolve and the validate tasks, every evolve step and every
        validation, all read-only; its own working directory and dsh home. No raw resources, nothing of an
        evaluation."""
        p, d = self.p, self.dir
        return [[str(p.plugins), '/plugins', 'ro'], [str(p.blobs), p.blobs_in_box(), 'ro'],
                [str(self.c.static_dir), '/static-plugins', 'ro'],
                [str(p.task_dir('evolve')), '/tasks/evolve-tasks', 'ro'], [str(p.task_dir('validate')), '/tasks/validate-tasks', 'ro'],
                [str(p.evolve_steps), '/runs-data/evolve-steps', 'ro'], [str(p.validate_steps), '/runs-data/validate-steps', 'ro'],
                [str(d / 'workdir'), self.inside(d / 'workdir'), 'rw'], [str(d / 'dsh_home'), self.inside(d / 'dsh_home'), 'rw']]

    def _outer_clone(self, box: Box, clone: Path) -> None:
        o = self.o
        inside = self.inside(clone)
        box.run(['git', 'clone', '-q', '--no-hardlinks', '/plugins', inside], user=PROPOSER)
        box.run(['git', 'checkout', '-q', '-B', o.branch, o.ckpt], user=PROPOSER, cwd=inside)
        box.run(['sh', '-c', f'echo {o.ckpt} > .git/ae-base && echo {o.run_id}/cycle-{o.cycle} > .git/ae-run-step && '
                             'echo outer > .git/ae-role'], user=PROPOSER, cwd=inside)
        for name, text in (('reference-transaction', HOOK.format(branch=o.branch)), ('pre-commit', PRE_COMMIT)):
            hook = clone / '.git/hooks' / name
            write_text(hook, text, 0o755)
            os.chown(hook, uid_of(PROPOSER), uid_of(PROPOSER))

    def _outer_facts(self, attempt: int, failed: dict | None) -> dict:
        o, d = self.o, self.dir
        return {'user': PROPOSER, 'process': self.p.id, 'run': o.run_id, 'cycle': str(o.cycle), 'branch': o.branch,
                'cycle_steps': o.cycle_steps, 'commit_before': o.ckpt, 'workdir': self.inside(d / 'workdir'),
                'dsh_home': self.inside(d / 'dsh_home'), 'attempt': attempt,
                'record': f'{aerules.EVOLUTIONS}/{o.run_id}/cycle-{o.cycle}/{aerules.OUTER_RECORD_NAME}',
                'cycle_facts': digest.cycle_facts(o.run_id, o.cycle, o.facts, o.ckpt, o.branch),
                'failed': ({'status': failed['status'], 'error': (failed.get('error') or '')[:4000], 'committed': True}
                           if failed else None)}

    def _outer_session(self, box: Box, model: models.Model, attempt: int, failed: dict | None) -> dict:
        """One outer proposer session, then what it left: its branch's commit, through the gate. Returns {status:
        committed | no commit | refused | failed, commit, error}."""
        o, p, d = self.o, self.p, self.dir
        clone = d / 'workdir'
        workdir, home = self.inside(clone), self.inside(d / 'dsh_home')
        native = [g for g in taskconf.NATIVE_TOOL_GROUPS if g not in dshcfg.OUTER_NATIVE_OFF]
        session = dshcfg.session_config(self.defaults, 'outer', self._outer_facts(attempt, failed))
        write_text(d / 'engine/outer.runtime.patch.yml', dshcfg.patch(
            model=model, workspace=workdir, native_tools=native, session=session, persona=self._persona('outer')))
        kickoff = (OUTER_RETRY_KICKOFF.format(error=(failed.get('error') or '')[:3000], workdir=workdir, branch=o.branch)
                   if failed else OUTER_KICKOFF.format(cycle=o.cycle, branch=o.branch, workdir=workdir))
        write_text(d / 'engine/kickoff.txt', kickoff + '\n')
        run_cycle = f'{o.run_id}/cycle-{o.cycle}'
        env = {'DSH_HOME': home, 'PATH': ENGINE_PATH, model.key_env: model.key, 'AE_ROLE': 'outer', 'AE_WORKDIR': workdir,
               'AE_BASE': o.ckpt, 'AE_BRANCH': o.branch, 'AE_RUN_STEP': run_cycle}
        cmd = ['dsh', '--profile', 'outer', '--patch', self.inside(d / 'engine/outer.runtime.patch.yml'), kickoff]
        code = None
        for go in (1, 2):
            head = gitx.rev(clone, 'HEAD')
            code = self._session(box, cmd, user=PROPOSER, cwd=workdir, masks=[], env=env, out=d / 'engine',
                                 minutes=PROPOSER_HARD_MINUTES, what=f'outer proposer (attempt {attempt})')
            infra = digest.session_facts(d / 'dsh_home').get('infra_error') if code != 0 else None
            if not infra and box.oom_kills() and code in (137, -9):
                infra = 'OUT_OF_MEMORY'
            # the infrastructure failed before this session committed anything: wait, and start it once more
            if go == 1 and infra and gitx.rev(clone, 'HEAD') == head:
                log(f'outer proposer: its session ended on an infrastructure failure ({infra}); starting it again in 3 minutes')
                time.sleep(180)
                continue
            break
        res: dict = {'status': 'no commit', 'commit': None, 'exit_code': code}
        try:
            tip = gitx.fetch_branch(p.plugins, clone, o.branch)
        except AeError as e:
            return {**res, 'status': 'failed', 'error': str(e)}
        if tip is None:
            return {**res, 'status': 'failed', 'error': f'the branch {o.branch} is gone from the clone'}
        if tip == o.ckpt:
            return res
        problems = gate.check_outer(p, self.c, o.ckpt, tip, run_cycle)
        if problems:
            write_text(d / f'engine/refused-{attempt}.txt', gitx.git(
                p.plugins, 'show', '--stat=200', '--format=commit %H%nparent %P%ndate   %cI%n%n    %s%n', tip, check=False) + '\n')
            gitx.forget_unreachable(p.plugins)
            return {**res, 'status': 'refused', 'refused': tip,
                    'error': f'the engine does not take the commit {tip[:12]} ({len(problems)} problem(s)):\n' + '\n'.join(problems)}
        gitx.set_branch(p.plugins, o.branch, tip, o.ckpt)
        gitx.checkout(p.plugins, o.branch)
        return {**res, 'status': 'committed', 'commit': tip}


def task_service_failure(broken: dict[str, str]) -> str:
    """The infra_error of a task whose own services did not start (r2 grills G40, D35): which, and why."""
    return 'TASK_SERVICE: ' + '; '.join(f'{svc} did not start: {" ".join(str(why).split())[:300]}'
                                        for svc, why in sorted(broken.items()))


def environment_reward(verify_dir: Path) -> int | float | None:
    """A task's reward: `environment_reward` of its verify_last/result.json, a number from 0 to 1 (how it is decided
    is the task's own verify_last's business: 0 or 1 where a task is right or wrong, a share where it is scored).
    None: verify_last gave none, or what it gave is no such number."""
    try:
        data = json.loads((Path(verify_dir) / 'result.json').read_text())
    except (OSError, ValueError):
        return None
    r = data.get('environment_reward') if isinstance(data, dict) else None
    if isinstance(r, bool) or not isinstance(r, (int, float)) or not 0 <= r <= 1:      # (a NaN is not within 0..1)
        return None
    return int(r) if r in (0, 1) else round(float(r), 4)


def undo_step(proc: Process, run_id: str, idx: str, phase: str | None = None) -> list[str]:
    """An evolve step, or a phase of it, counts no more (--redo: ae/run.py): what it left on disk is removed, not put
    aside. `phase` 'propose': step.json says the phase has not ended and proposer/ goes; the tasks' results and the
    digest stay. 'tasks': the step's directory goes. None (a step after the one that is done again): its directory
    and what earlier attempts at it left beside it (step-<idx>.unfinished-*). The step's state is changed before
    anything is removed, so a run that dies here finds a step that has not done the phase. A propose phase asked for
    again of a step whose tasks have not ended is nothing to undo: that step goes on in its tasks as one that was
    killed does. Returns the blobs the step's propose phase had brought into the store: once the branch is back, the
    caller drops those that no commit links to."""
    d = proc.evolve_steps / run_id / f'step-{idx}'
    st = read_json(d / STATE_FILE)
    done = (st.get('phases') or {}) if isinstance(st, dict) else {}
    taken = list((st.get('blobs_taken') if isinstance(st, dict) else None) or [])
    if phase == 'propose':
        if 'tasks' not in done:
            return []
        done.pop('propose', None)
        st['blobs_taken'] = []
        write_json(d / STATE_FILE, st)
        gone = [d / 'proposer']
    else:
        (d / STATE_FILE).unlink(missing_ok=True)
        gone = [d] + (sorted(d.parent.glob(f'{d.name}.unfinished-*')) if phase is None else [])
    for g in gone:
        if g.is_dir() and not g.is_symlink():
            shutil.rmtree(g)
        elif g.is_symlink() or g.exists():
            g.unlink()
        else:
            continue
        log(f'step-{idx}: {g.relative_to(d.parent)} is removed')
    return taken


def reward(results: list[dict]) -> float | None:
    """A step's reward: the mean of its tasks' rewards (a task without one counts as 0). Where every task's reward
    is 0 or 1 it is the share of the tasks that have 1."""
    return round(sum(r.get('environment_reward') or 0 for r in results) / len(results), 4) if results else None


def _tail(path: Path, n: int = 1500) -> str:
    try:
        return path.read_text(errors='replace')[-n:]
    except OSError:
        return ''
