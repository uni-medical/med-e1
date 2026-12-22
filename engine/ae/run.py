"""run_process: a run of a process. Cycles of evolve steps, validations, the outer proposer, a compare, and the run's
records.

A run with evolve tasks evolves the plugins in cycles, for as long as it is run. Cycle k is cycle_steps evolve steps
on one batch of the evolve tasks (the k-th batch of batch_size tasks), on the branch run-<i>_cycle-<k>: after each
step that step's proposer changes the plugins. Then the cycle is validated: the checkpoint the cycle began at (A) and
the branch's tip (B) are each put to the validate tasks, validate_repeats times a task (what a checkpoint already has
is not run again: a result belongs to what a task session sees of a checkpoint, its task tree, so A is not done anew),
report_verification.sh turns each one's results into its report, and select_validation.sh says A or B: the one that is
kept. Then the outer proposer, on the branch of the next cycle, which starts at the checkpoint that was kept: it
changes the step proposers' strategy (bundles/evolve-proposer), nothing else, and the next cycle begins at its commit.
Before the first cycle the checkpoint the run starts from, the frontier, is validated (cycle 0).

A run has no last cycle. It ends when it is told to (--finish):
    cycle   when the cycle it stands in has been validated (at once, when it stands between two cycles): the
            checkpoint the last validation kept is compared with the frontier, and the run ends
    now     the same at once: a cycle that has not been validated is left as it is
    stop    the run ends as it stands, without a compare
The compare: the frontier and the candidate are evaluated on the evaluate tasks (evaluate_repeats times each, in
steps of batch_size tasks; what a checkpoint already has is not run again), report_verification.sh turns each one's
results into its report, compare_verification.sh says + or -, and on + the candidate is the new frontier.

A run without evolve tasks evaluates the frontier and reports it; given a checkpoint (--ckpt: a branch or a commit of
plugins/), it evaluates and reports that one instead, and the frontier does not move either way. Such a run of a
checkpoint may name the model of its task sessions (--model-effort-task) where it is to be another one than the
process's (configs.json): how the same checkpoint does with another model. An evaluation result belongs to the model
that gave it as well as to its checkpoint: a row of evaluations.jsonl says `model` where it is not the process's own,
and a run counts and reports the rows of its own model alone.

    runs-data/evolve-steps/<run>/<run>-record-evolve.json       the evolve steps
    runs-data/validate-steps/<run>/<run>-record-validate.json   the cycles: what was validated, kept, and the outer
    runs-data/validate-steps/validations.jsonl                  every validation result: (task tree, task, repeat)
    runs-data/evaluate-steps/<run>/<run>-record-evaluate.json   the run, and its compare (no session ever sees it)
    runs-data/evaluate-steps/<run>/run.json, reports/           the run's arguments, the compare's reports
    runs-data/evaluate-steps/evaluations.jsonl                  every evaluation result: (checkpoint, task, repeat),
                                                                and `model` where it is not the process's own

One cluster a run (ae/cluster.py). A run stops at its breakpoints (--break): after a phase of an evolve step
(step-<j>:tasks, step-<j>:propose; tasks, propose: of every step) or of a cycle (cycle-<k>:validate, cycle-<k>:outer;
validate, outer: of every cycle). It ends there as a run that ends, with exit code 3 and `stopped_at` in its records,
and the same command goes on from that boundary. So does a run that was killed: what was done is on disk. --redo
step-<j>:<phase> goes back to before a phase of the step the run stands in, or of an earlier step of the same cycle,
and goes on from there: what that phase and everything after it left counts no more and is removed. None of --break,
--redo and --finish is an argument of the run: a run that goes on may name others.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import digest, gitx, models, notify, rawres
from .cluster import Cluster
from .process import Process
from .step import PHASES, Outer, OuterSpec, Step, StepSpec, TaskRef, undo_step
from .taskconf import read_engine
from .util import MAX_TASK_USERS, RUN_ID, AeError, GlobalLock, append_jsonl, chunks, log, read_json, read_jsonl, run, utcnow, write_json

EVALUATE_ROUNDS = 3         # how often missing results are tried when sessions end on infrastructure failures
EVALUATE_WAIT = float(os.environ.get('AE_EVALUATE_RETRY_WAIT', 60))     # seconds before the second round (the third: twice)
BREAK_EXIT_CODE = 3
STEP_BREAK = re.compile(r'^step-([1-9][0-9]*)(?::(tasks|propose))?$')
CYCLE_BREAK = re.compile(r'^cycle-(0|[1-9][0-9]*):(validate|outer)$')
CYCLE_PHASES = ('validate', 'outer')
FINISH = ('cycle', 'now', 'stop')
# what makes a run the run it is: a run that goes on is given the same
RUN_ARGUMENTS = ('evolve_tasks', 'validate_tasks', 'evaluate_tasks', 'batch_size', 'cycle_steps', 'validate_repeats',
                 'evaluate_repeats')


@dataclass
class RunArgs:
    process_id: str
    run_id: str
    evolve_tasks: list[str]
    evaluate_tasks: list[str]
    batch_size: int
    validate_tasks: list[str] = field(default_factory=list)
    cycle_steps: int = 0            # the evolve steps of a cycle: a batch of evolve tasks is done this often
    validate_repeats: int = 1
    evaluate_repeats: int = 1
    static_commits: dict[str, str] = field(default_factory=dict)
    concurrency: int = 0            # task sessions at once; 0: as many as a batch has
    ckpt: str = ''                  # without evolve tasks: the checkpoint evaluated instead of the frontier (a branch or a commit)
    model_effort_task: str = ''     # with ckpt: the model of the run's task sessions, where it is not the process's
    breaks: list[str] = field(default_factory=list)
    redo: list[str] = field(default_factory=list)
    finish: str = ''                # cycle | now | stop: how a run with evolve tasks ends


class Breakpoint(Exception):
    """The run is at a boundary a breakpoint names: it stops here."""

    def __init__(self, where: str):
        super().__init__(f'breakpoint {where}')
        self.where = where


class Breaks:
    """The run's breakpoints: step-<j>:<phase>, step-<j> (after the step), <phase> (of every step); cycle-<k>:<phase>,
    <phase> (of every cycle). Each is the boundary after a phase that this attempt ran."""

    def __init__(self, specs: list[str]):
        self.specs = [parse_break(s) for s in specs]

    def at(self, idx: str, phase: str) -> None:
        """After a phase of an evolve step."""
        if any(s in (f'step-{idx}:{phase}', phase) for s in self.specs):
            raise Breakpoint(f'step-{idx}:{phase}')

    def at_cycle(self, k: int, phase: str) -> None:
        """After a phase of a cycle."""
        if any(s in (f'cycle-{k}:{phase}', phase) for s in self.specs):
            raise Breakpoint(f'cycle-{k}:{phase}')


def parse_break(spec: str) -> str:
    s = (spec or '').strip().lower()
    m = STEP_BREAK.match(s)
    if m:
        return f'step-{m[1]}:{m[2] or "propose"}'
    m = CYCLE_BREAK.match(s)
    if m and not (m[1] == '0' and m[2] == 'outer'):         # (cycle 0 is the validation of where the run starts)
        return s
    if s in PHASES or s in CYCLE_PHASES:
        return s
    raise AeError(f'{spec!r} is no breakpoint: step-<j>:tasks, step-<j>:propose (or step-<j>), tasks, propose, '
                  'cycle-<k>:validate, cycle-<k>:outer, validate, outer')


def parse_redo(spec: str) -> tuple[str, str]:
    m = STEP_BREAK.match((spec or '').strip().lower())
    if not m or not m[2]:
        raise AeError(f'{spec!r}: what is done again is step-<j>:tasks or step-<j>:propose')
    return m[1], m[2]


def check_verify_raw(p: Process, need: dict[str, list[str]]) -> None:
    """The raw resources the tasks' verify_last read (task.engine.yml verify_raw_resources): a run starts only when
    every one of them is usable; a verification without what it reads would give wrong rewards."""
    usable, known = rawres.usable(p.raw), set(rawres.ids(p.raw))
    lacking = [f'{rid} ({"not usable now" if rid in known else "not in raw_resources/index.json"}; read by '
               + ', '.join(ts[:3]) + (f' and {len(ts) - 3} more' if len(ts) > 3 else '') + ')'
               for rid, ts in sorted(need.items()) if rid not in usable]
    if lacking:
        raise AeError('the verify_last of these tasks reads raw resources that are not usable: ' + '; '.join(lacking)
                      + '. The run starts when they are')


def check_judges(need: dict[str, list[str]]) -> None:
    """The judges the tasks' verify_last ask (task.engine.yml judge): a run starts only when an endpoint of
    models.yml serves every one of them."""
    lacking = []
    for spec, ts in sorted(need.items()):
        try:
            models.resolve(spec, judge=True)
        except AeError as e:
            lacking.append(f'{spec} (asked by {", ".join(ts[:3])}' + (f' and {len(ts) - 3} more' if len(ts) > 3 else '') + f'): {e}')
    if lacking:
        raise AeError('the verify_last of these tasks asks judges that no endpoint serves: ' + '; '.join(lacking))


def batch(tasks: list[str], batch_size: int, k: int) -> list[str]:
    """The k-th batch (k = 1, 2, ...) of a run's evolve tasks, the batch of its k-th cycle: batch_size tasks in the
    order given, from where the batch before it ended; after the last task comes the first again. Every batch is
    full."""
    start = (k - 1) * batch_size
    return [tasks[(start + i) % len(tasks)] for i in range(batch_size)]


def cycle_of(j: int, cycle_steps: int) -> int:
    """The cycle (1, 2, ...) of evolve step j."""
    return (j - 1) // cycle_steps + 1


def points(x) -> str:
    return f'{100 * x:.1f}' if isinstance(x, (int, float)) and not isinstance(x, bool) else '?'


def validate_line(pid: str, run_id: str, k: int, kept: str | None, start: dict, now: dict, labels: dict | None = None) -> str:
    """What a person is told after a validation (r3 grills G17, D21): which checkpoint was kept, and for each kind of
    task the score of the checkpoint that was kept against the score of the checkpoint the run started from, in
    points. `start`, `now`: the reports' scores."""
    name = lambda b: (labels or {}).get(b) or b      # noqa: E731
    if k == 0:
        return (f'{pid} {run_id} cycle-0 validate：起点 ' + ' / '.join(f'{name(b)} {points(v)}' for b, v in now.items())
                + '；继续跑')
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)      # noqa: E731
    deltas = ' / '.join(f'{name(b)} ' + (f'{100 * (v - start[b]):+.1f}' if num(v) and num(start.get(b)) else '?')
                        for b, v in now.items())
    return f'{pid} {run_id} cycle-{k} validate：留 {kept}；相对起点 {deltas}；继续跑'


class Run:
    def __init__(self, a: RunArgs):
        self.a = a
        self.p = Process(a.process_id)
        self.evolve_dir = self.p.evolve_steps / a.run_id
        self.validate_dir = self.p.validate_steps / a.run_id
        self.evaluate_dir = self.p.evaluate_steps / a.run_id
        self.evolve_path = self.evolve_dir / f'{a.run_id}-record-evolve.json'
        self.validate_path = self.validate_dir / f'{a.run_id}-record-validate.json'
        self.evaluate_path = self.evaluate_dir / f'{a.run_id}-record-evaluate.json'
        self.scripts = self.p.reproduce / a.run_id / 'verifications'
        self.ckpt: str | None = None    # the commit --ckpt named when the run began (a run that goes on keeps it)
        self.evo: dict | None = None
        self.val: dict | None = None
        self.ev: dict = {}
        self.validate_judges: set[str] = set()      # the judges the validate tasks name (their task.engine.yml)
        self._judges_key: str | None = None         # who judges, where it is not who the tasks name (_val_key)
        # the model of the run's task sessions where it is not the process's own (--model-effort-task), as its spec;
        # '': the process's. An evaluation result is kept under it (_have)
        self._model: str | None = None

    @property
    def model(self) -> str:
        if self._model is None:
            given = models.parse(self.a.model_effort_task).spec if self.a.model_effort_task else ''
            self._model = '' if given == models.parse(self.p.configs['model_effort_task']).spec else given
        return self._model

    @property
    def concurrency(self) -> int:
        return min(self.a.concurrency or self.a.batch_size, self.a.batch_size)

    # ------------------------------------------------------------------ checks
    def _check(self) -> None:
        a, p = self.a, self.p
        if not RUN_ID.match(a.run_id):
            raise AeError(f'run id {a.run_id!r} is not run-<i> (i >= 1)')
        if not 1 <= a.batch_size <= MAX_TASK_USERS:
            raise AeError(f'the batch size is 1..{MAX_TASK_USERS}: the i-th task of a step is done by the user task-<i>, '
                          f'and the host has {MAX_TASK_USERS} of them')
        if a.concurrency < 0:
            raise AeError('the concurrency is how many task sessions run at once: at least 1')
        if a.evaluate_repeats < 1 or a.validate_repeats < 1:
            raise AeError('evaluate repeats and validate repeats are at least 1')
        if not a.evaluate_tasks:
            raise AeError('a run has evaluate tasks: the frontier is decided by them')
        if a.finish and a.finish not in FINISH:
            raise AeError(f'--finish is one of {", ".join(FINISH)}')
        if a.evolve_tasks:
            if a.cycle_steps < 1:
                raise AeError('with evolve tasks, cycle steps is at least 1: the steps a batch is done for')
            if not a.validate_tasks:
                raise AeError('a run with evolve tasks has validate tasks: what a cycle changed is kept or dropped by them')
        elif a.cycle_steps or a.validate_tasks or a.finish or a.redo:
            raise AeError('without evolve tasks the run only evaluates the frontier: no cycle steps, no validate tasks, '
                          'no --finish, no --redo')
        if a.ckpt:
            if a.evolve_tasks:
                raise AeError('--ckpt is of a run without evolve tasks: it evaluates that checkpoint instead of the '
                              'frontier. A run with evolve tasks evolves the frontier')
            if not gitx.rev(p.plugins, a.ckpt):
                raise AeError(f'--ckpt {a.ckpt}: not a checkpoint of {p.id} (a branch or a commit of plugins/)')
        if a.model_effort_task:
            if a.evolve_tasks or not a.ckpt:
                raise AeError('--model-effort-task is of a run that evaluates a checkpoint and nothing else (--ckpt, no '
                              'evolve tasks): how that checkpoint does with another model. Every other run has the '
                              'process\'s model (configs.json), and so has the frontier')
            models.resolve(a.model_effort_task)              # its endpoint and key are there
        kinds = p.all_tasks()
        verify_raw: dict[str, list[str]] = {}              # raw resource -> the tasks whose verify_last reads it
        judges: dict[str, list[str]] = {}                  # judge -> the tasks whose verify_last asks it
        for tasks, kind in ((a.evolve_tasks, 'evolve'), (a.validate_tasks, 'validate'), (a.evaluate_tasks, 'evaluate')):
            if len(set(tasks)) != len(tasks):
                raise AeError(f'the {kind} tasks name a task twice')
            for t in tasks:
                # an evolve step has evolve tasks and a validation validate tasks; a compare may have any task of
                # the process, whatever it is kept as (r3 grills G18: a bench is evaluated whole)
                if t not in kinds or (kind != 'evaluate' and kinds[t] != kind):
                    raise AeError(f'{t} is not ' + ('a task' if kind == 'evaluate' else f'{"an" if kind[0] == "e" else "a"} {kind} task')
                                  + f' of {p.id} (tasks/{kind if kind != "evaluate" else "<kind>"}-tasks/<bench>/<name>/task/TASK.md)')
                eng = read_engine(p.task_path(t)[1])         # its task.engine.yml is valid
                for rid in eng['verify_raw_resources']:
                    verify_raw.setdefault(rid, []).append(t)
                if eng['judge']:
                    judges.setdefault(eng['judge'], []).append(t)
                    if kind == 'validate':
                        self.validate_judges.add(eng['judge'])
        check_verify_raw(p, verify_raw)
        check_judges(judges)
        names = ('report_verification.sh',) + (('select_validation.sh', 'compare_verification.sh') if a.evolve_tasks else ())
        for name in names:
            f = self.scripts / name
            if not f.is_file():
                raise AeError(f'{f} does not exist: a run needs it')
            f.chmod(f.stat().st_mode | 0o111)
        [parse_break(b) for b in a.breaks]
        [parse_redo(r) for r in a.redo]
        for role in ('task',) + (('proposer',) if a.evolve_tasks else ()):
            p.model(role)                                    # its endpoint and key are there

    def _check_blobs(self) -> None:
        """The blobs that the checkpoints the run starts from link to are in the store: the frontier's, and those of
        the branch a run that goes on stands on. (A process's blob store may be elsewhere, the same one for the
        processes it goes on from: what was not brought there shows here and not in the middle of a run.)"""
        p = self.p
        tips = {p.frontier()} | ({self.ckpt} if self.ckpt else set())
        last = ((self.evo or {}).get('steps') or [{}])[-1]
        tip = gitx.rev(p.plugins, f'refs/heads/{last["branch"]}') if last.get('branch') else None
        if tip:
            tips.add(tip)
        missing = sorted({b for t in tips for b in gitx.blob_links(p.plugins, t) if not (p.blobs / b).exists()})
        if missing:
            raise AeError(f'{len(missing)} blob(s) that the run\'s starting checkpoint links to are not in {p.blobs}: '
                          + ', '.join(missing[:5]) + (' ...' if len(missing) > 5 else '')
                          + '. Bring them there before the run starts')

    # ------------------------------------------------------------------ records
    def _save(self) -> None:
        if self.evo is not None:
            write_json(self.evolve_path, self.evo)
        if self.val is not None:
            write_json(self.validate_path, self.val)
        write_json(self.evaluate_path, self.ev)

    @staticmethod
    def _put(items: list[dict], entry: dict) -> None:
        for i, s in enumerate(items):
            if s.get('idx') == entry['idx']:
                items[i] = entry
                return
        items.append(entry)

    @staticmethod
    def _find(items: list[dict], idx: str) -> dict | None:
        return next((s for s in items if s.get('idx') == idx), None)

    def _statics(self) -> dict[str, str]:
        """The run's static plugins at the commits it uses: each one's master, or the commit the run was given."""
        return {name: self.p.static_commit(name, self.a.static_commits.get(f'static_{name}') or self.a.static_commits.get(name))
                for name in self.p.all_static()}

    def _new_records(self, statics: dict[str, str]) -> None:
        a, p = self.a, self.p
        common = {'run_id': a.run_id, 'status': 'running', 'started_at': utcnow(),
                  'static_plugins': [f'static_{n}' for n in statics], 'static_plugins_commits': list(statics.values()),
                  'batch_size': a.batch_size, 'concurrency': self.concurrency, 'frontier_before': p.frontier()}
        self.ev = {**common, **({'ckpt': self.ckpt} if self.ckpt else {}),
                   **({'model_effort_task': self.model} if self.model else {}), 'evaluate_tasks': list(a.evaluate_tasks),
                   'evaluate_repeats': a.evaluate_repeats, 'compares': []}
        self.evo = {**common, 'evolve_tasks': list(a.evolve_tasks), 'cycle_steps': a.cycle_steps, 'steps': []} \
            if a.evolve_tasks else None
        self.val = {**common, 'validate_tasks': list(a.validate_tasks), 'validate_repeats': a.validate_repeats,
                    'cycles': []} if a.evolve_tasks else None

    def _set(self, **kw) -> None:
        for rec in (self.ev, self.evo, self.val):
            if rec is not None:
                rec.update(kw)

    # ------------------------------------------------------------------ main
    def run(self) -> dict:
        a, p = self.a, self.p
        log(p.large_line())                 # (first of all: what is not there is what the checks then stumble over)
        if p.large_problems():
            raise AeError('\n'.join(p.large_problems()))
        self._check()
        with GlobalLock(f'{p.id} {a.run_id}'):
            given = {k: getattr(a, k) for k in RUN_ARGUMENTS}
            old = read_json(self.evaluate_dir / 'run.json')
            if old and {k: old.get(k) for k in RUN_ARGUMENTS} != given:
                raise AeError(f'{self.evaluate_dir}/run.json has other arguments: go on with the same ones, or use a new run id')
            if old and (old.get('ckpt') or '') != a.ckpt:
                raise AeError(f'{self.evaluate_dir}/run.json has another --ckpt ({old.get("ckpt") or "none: the frontier"}): '
                              'go on with the same one, or use a new run id')
            if old and (old.get('model_effort_task') or '') != self.model:
                raise AeError(f'{self.evaluate_dir}/run.json has another --model-effort-task '
                              f'({old.get("model_effort_task") or "none: the model of the process"}): a run has one '
                              'model; go on with the same one, or use a new run id')
            statics = self._statics()
            self.ev = read_json(self.evaluate_path)
            self.evo = read_json(self.evolve_path) if a.evolve_tasks else None
            self.val = read_json(self.validate_path) if a.evolve_tasks else None
            if not self.ev:
                self.ckpt = gitx.rev(p.plugins, a.ckpt) if a.ckpt else None
                self._new_records(statics)
                self.hashes = {t: p.task_hash(t) for t in dict.fromkeys(a.evolve_tasks + a.validate_tasks + a.evaluate_tasks)}
                write_json(self.evaluate_dir / 'run.json', {**given, 'task_hashes': self.hashes,
                                                            **({'ckpt': a.ckpt, 'ckpt_commit': self.ckpt} if a.ckpt else {}),
                                                            **({'model_effort_task': self.model} if self.model else {})})
            else:
                self.ckpt = old.get('ckpt_commit') if a.ckpt else None     # what it named when it began, not what it names now
                self.hashes = old['task_hashes']
                changed = [t for t, h in self.hashes.items() if p.task_hash(t) != h]
                if changed:
                    raise AeError(f'tasks changed since {a.run_id} started: {changed}; restore them, or use a new run id')
                if self.ev.get('status') == 'done':
                    log(f'{a.run_id} is done already')
                    return self.ev
                self._adopt_statics(statics)
            self.breaks = Breaks(a.breaks)
            self._set(status='running', concurrency=self.concurrency)
            for rec in (self.ev, self.evo, self.val):
                if rec is not None:
                    rec.pop('stopped_at', None)
            self._save()
            if a.evolve_tasks:
                p.open_tasks('evolve')
                p.open_tasks('validate')
            for line in rawres.seal(p.raw):
                log(f'raw resource {line}')
            self._check_blobs()
            self.cluster = Cluster(p, a.run_id, self.concurrency, bool(a.evolve_tasks), statics)
            try:
                self.cluster.create()
                if a.evolve_tasks:
                    self._cycle_loop()
                elif self.ckpt:
                    self._evaluate_ckpt(1, self.ckpt)
                else:
                    self._compare(1, None)
                self._set(status='done', frontier_after=p.frontier(), ended_at=utcnow())
                self._save()
                log(f'{a.run_id} is done; the frontier is {p.frontier()[:12]}')
            except Breakpoint as b:
                self._set(status='stopped', stopped_at=b.where)
                self._save()
                log(f'breakpoint {b.where}: the run stops here; the same command goes on from this boundary')
                raise
            except BaseException:
                self._set(status='failed')
                self._save()
                raise
            finally:
                self.cluster.teardown()
            return self.ev

    def _adopt_statics(self, statics: dict[str, str]) -> None:
        """A run that goes on takes the process's static plugins as they are now, as it takes the engine as it is
        now: the fixed prompts belong with the engine's version. The records say so."""
        names = [f'static_{n}' for n in statics]
        was = dict(zip(self.ev.get('static_plugins') or [], self.ev.get('static_plugins_commits') or []))
        now = dict(zip(names, statics.values()))
        if was == now:
            return
        moved = [{'id': n, 'from': was.get(n), 'to': c} for n, c in now.items() if was.get(n) != c]
        for rec in (self.ev, self.evo, self.val):
            if rec is not None:
                rec.update({'static_plugins': names, 'static_plugins_commits': list(statics.values())})
                rec.setdefault('static_changes', []).append({'time': utcnow(), 'changes': moved})
        log('the static plugins changed since this run last ran; it goes on with them as they are now ('
            + ', '.join(f'{m["id"]} {(m["from"] or "new")[:8]} -> {m["to"][:8]}' for m in moved) + ')')

    # ------------------------------------------------------------------ evolve
    def _cycle(self, k: int) -> dict | None:
        return self._find(self.val['cycles'], f'cycle-{k}')

    def _redo(self) -> None:
        """--redo step-<x>:<phase>: the run goes back to before that phase of step x and goes on from there. x is the
        step the run stands in or an earlier one of the same cycle, and the validation of that cycle has not begun.
        What the phase and everything after it left counts no more, and is removed rather than put aside: the
        directories of the steps after x (of x itself its proposer's, or all of it when its tasks are done again),
        their records, their commits (the cycle's branch returns to where step x began) and the blobs that only those
        commits linked to. Of several --redo the earliest step, and of it the earlier phase, is the one: the others
        are within what it does again. The evaluate record says what was undone (`redos`); the evolve record holds
        the steps that count and nothing else.

        The order is the one a run that dies in the middle can go on from without --redo: step x's own state first
        (it says the phase has not ended), then the records, then the later steps' directories, the branch, the
        blobs."""
        a, p = self.a, self.p
        if not a.redo:
            return
        steps = self.evo['steps']
        idx, phase = min((parse_redo(r) for r in a.redo), key=lambda r: (int(r[0]), PHASES.index(r[1])))
        x, last = int(idx), int(steps[-1]['idx']) if steps else 0
        k = cycle_of(x, a.cycle_steps)
        if x > last:
            raise AeError(f'step-{idx} cannot be done again: the run '
                          + (f'stands in step-{last}' if last else 'has no step yet')
                          + ' and has not come to it. Leave --redo out to go on')
        cyc = self._cycle(k)
        if last > k * a.cycle_steps or (cyc or {}).get('b'):
            raise AeError(f'step-{idx} cannot be done again: the validation of cycle {k}, which follows it, has begun '
                          f'(the run stands in step-{last}). A step is done again as long as its cycle has not been '
                          'validated; leave --redo out to go on')
        rec = self._find(steps, idx)
        undone = [s for s in steps if int(s['idx']) > x]
        branch = rec.get('branch') or f'{a.run_id}_cycle-{k}'
        tip, base = gitx.rev(p.plugins, f'refs/heads/{branch}'), rec['commit_before']
        said = ('idx', 'status', 'commit_before', 'commit_after', 'reward')
        entry = {'time': utcnow(), 'redo': f'step-{idx}:{phase}', 'given': list(a.redo), 'branch': branch,
                 'tip_before': tip, 'tip_after': base, 'step': {key: rec.get(key) for key in said},
                 'undone_steps': [{key: s.get(key) for key in said} for s in undone], 'blobs_removed': []}
        after = (f'; step-{undone[0]["idx"]} after it counts no more' if len(undone) == 1 else
                 f'; step-{undone[0]["idx"]} .. step-{undone[-1]["idx"]} after it count no more' if undone else '')
        log(f'step-{idx}: its phase {phase} is done again' + (', and what follows it' if phase != PHASES[-1] else '') + after)
        taken = undo_step(p, a.run_id, idx, phase)
        began = ('idx', 'cycle', 'branch', 'commit_before', 'tasks', 'batch')       # step x as a step that has begun
        steps[:] = [s for s in steps if int(s['idx']) < x] + [{'status': 'running', **{key: rec[key] for key in began if key in rec}}]
        self.ev.setdefault('redos', []).append(entry)
        self._save()
        for s in reversed(undone):
            taken += undo_step(p, a.run_id, s['idx'])
        if tip and tip != base:
            gitx.set_branch(p.plugins, branch, base)
            gitx.checkout(p.plugins, branch)
            gitx.forget_unreachable(p.plugins)              # the repository holds the commits that count
            log(f'step-{idx}: {branch} is back at {base[:12]} (from {tip[:12]})')
        entry['blobs_removed'] = [name for name, _ in p.drop_blobs(taken)]
        self._save()

    def _kept(self) -> tuple[int, str]:
        """(cycle, commit) of what the last validation kept (cycle 0: the checkpoint the run started from)."""
        for c in reversed(self.val['cycles']):
            if c.get('validate') == 'done':
                return int(c['idx'].split('-')[1]), c['kept_commit']
        raise AeError(f'{self.a.run_id} has validated nothing yet: there is nothing to compare')

    def _finish(self, how: str) -> None:
        """The run ends as it was told to (--finish): after a compare of what the last validation kept, or without."""
        p = self.p
        if how == 'stop':
            self.ev['finish'] = {'how': how, 'time': utcnow()}
            log('--finish stop: the run ends as it stands, without a compare')
            return
        k, kept = self._kept()
        self.ev['finish'] = {'how': how, 'time': utcnow(), 'cycle': k, 'candidate': kept}
        self._save()
        log(f'--finish {how}: what the validation of cycle {k} kept ({kept[:12]}) is compared with the frontier '
            f'({p.frontier()[:12]}); then the run ends')
        c = self._find(self.ev['compares'], 'c1')
        if not (c and c.get('status') == 'done'):
            self._compare(1, kept)

    def _cycle_loop(self) -> None:
        a, p = self.a, self.p
        steps, cycles = self.evo['steps'], self.val['cycles']
        self._redo()
        if self.ev.get('finish') or a.finish in ('now', 'stop'):       # (a run that was finishing goes on finishing)
            if not cycles and (self.ev.get('finish') or {}).get('how', a.finish) != 'stop':
                raise AeError('--finish now: the run has validated nothing yet, there is nothing to compare; '
                              '--finish stop ends it as it stands')
            return self._finish((self.ev.get('finish') or {}).get('how') or a.finish)
        c0 = self._cycle(0)
        if not (c0 and c0.get('validate') == 'done'):
            start = (c0 or {}).get('a') or p.frontier()
            c0 = c0 or {'idx': 'cycle-0', 'status': 'running', 'a': start, 'steps': []}
            self._put(cycles, c0)
            self._save()
            log(f'cycle 0: the checkpoint the run starts from, {start[:12]}, is validated')
            self._validate(0, c0, start)
            c0.update({'kept': 'A', 'kept_commit': start, 'next': start, 'validate': 'done', 'status': 'done'})
            self._save()
            digest.build_validation(p)
            notify.send(p.raw, validate_line(p.id, a.run_id, 0, None, {}, c0.get('scores') or {}, c0.get('labels')))
            self.breaks.at_cycle(0, 'validate')
        k = 0
        while True:
            k += 1
            prev, cyc = self._cycle(k - 1), self._cycle(k)
            branch = f'{a.run_id}_cycle-{k}'
            if a.finish == 'cycle' and not self._find(steps, str((k - 1) * a.cycle_steps + 1)):
                return self._finish('cycle')            # the run stands between two cycles: cycle k has no step yet
            if cyc is None:
                if not gitx.branch_exists(p.plugins, branch):       # (the outer of the cycle before made it, else)
                    gitx.set_branch(p.plugins, branch, prev['next'], '')
                start = gitx.rev(p.plugins, f'refs/heads/{branch}')
                cyc = {'idx': f'cycle-{k}', 'status': 'running', 'branch': branch, 'a': start, 'steps': []}
                self._put(cycles, cyc)
                self._save()
                log(f'cycle {k}: {branch} starts at {start[:12]}')
            if cyc.get('status') == 'done':
                continue
            tasks = batch(a.evolve_tasks, a.batch_size, k)
            for j in range((k - 1) * a.cycle_steps + 1, k * a.cycle_steps + 1):
                idx = str(j)
                rec = self._find(steps, idx)
                if rec and rec.get('status') == 'done':
                    continue
                # a step that had begun goes on from the checkpoint it began on
                ckpt = (rec or {}).get('commit_before') or gitx.rev(p.plugins, f'refs/heads/{branch}')
                self._put(steps, {'idx': idx, 'cycle': k, 'status': 'running', 'branch': branch, 'commit_before': ckpt,
                                  'tasks': tasks, 'batch': k})
                self._save()
                mine = [s for s in steps if s.get('cycle') == k and int(s['idx']) < j]
                log(f'step-{j} (cycle {k}, its step {j - (k - 1) * a.cycle_steps} of {a.cycle_steps}) on {branch} '
                    f'({ckpt[:12]}): {len(tasks)} task(s)')
                spec = StepSpec(run_id=a.run_id, idx=idx, kind='evolve', ckpt=ckpt, branch=branch, cycle=k,
                                cycle_steps=a.cycle_steps, cycle_start=cyc['a'],
                                tasks=[TaskRef(t, self.hashes[t]) for t in tasks],
                                earlier=[{'step': f'step-{s["idx"]}', 'reward': s.get('reward')} for s in mine])
                res = Step(p, self.cluster, spec, breaks=self.breaks).run()
                res.pop('results', None)            # (they are in the step's own files; the record stays small)
                self._put(steps, {**res, 'cycle': k, 'batch': k})
                self._save()
                self.breaks.at(idx, 'propose')
            if cyc.get('validate') != 'done':
                self._select(k, cyc)
                self.breaks.at_cycle(k, 'validate')
            if a.finish == 'cycle':
                return self._finish('cycle')
            if not (cyc.get('outer') or {}).get('status'):
                self._outer(k, cyc)
                cyc['status'] = 'done'
                self._save()
                self.breaks.at_cycle(k, 'outer')
            cyc['status'] = 'done'
            self._save()

    # ------------------------------------------------------------------ validation
    def _val_key(self, ckpt: str) -> str:
        """What a checkpoint's validation results are kept under: its task tree (what a task session sees of it), and,
        where the validate tasks' judges are served under other names or efforts than the tasks say, who judges
        (models.judges_key). Results that other judges gave stay where they are and are not this key's: a checkpoint
        whose results were judged by others is validated again. The record says once who a key's judges are."""
        if self._judges_key is None:
            self._judges_key = models.judges_key(self.validate_judges)
            if self._judges_key and self.val is not None:
                asked = {}
                for spec in sorted(self.validate_judges):
                    model, effort = models.resolve(spec, judge=True).asked
                    asked[spec] = f'{model},{effort}' if effort else model
                if (self.val.get('judges') or {}).get(self._judges_key) != asked:
                    self.val.setdefault('judges', {})[self._judges_key] = asked
                    self._save()
        return self.p.task_tree(ckpt) + self._judges_key

    def _have_val(self, tree: str, task_id: str) -> int:
        h = self.hashes[task_id]
        return sum(1 for r in read_jsonl(self.p.validations)
                   if r['tree'] == tree and r['task_id'] == task_id and r.get('task_hash') == h)

    def _validate(self, k: int, cyc: dict, ckpt: str) -> None:
        """Fill in the (task, repeat) results that the task tree of a checkpoint lacks on the validate tasks, then its
        report. A session that ended on an infrastructure failure is no result: its place is validated again, a few
        rounds; when results are still missing then, the run fails and goes on later."""
        a, p = self.a, self.p
        tree = self._val_key(ckpt)
        where = self.validate_dir / f'cycle-{k}'
        for attempt in range(1, EVALUATE_ROUNDS + 1):
            have = {t: self._have_val(tree, t) for t in a.validate_tasks}
            todo = [t for r in range(1, a.validate_repeats + 1) for t in a.validate_tasks if have[t] < r]
            if not todo:
                if attempt == 1:
                    log(f'cycle {k}: {ckpt[:12]} has {a.validate_repeats} result(s) for every validate task already')
                break
            if attempt > 1:
                log(f'cycle {k}: {len(todo)} validation(s) of {ckpt[:12]} again after infrastructure failures (round {attempt})')
                time.sleep(EVALUATE_WAIT * (attempt - 1))
            else:
                log(f'cycle {k}: validating {ckpt[:12]}: {len(todo)} (task, repeat) to run')
            for part in chunks(todo, a.batch_size):
                n = len(cyc['steps']) + 1
                spec = StepSpec(run_id=a.run_id, idx=f'v{k}-{n}', kind='validate', ckpt=ckpt, cycle=k,
                                dir=where / f'step-{n}', tasks=[TaskRef(t, self.hashes[t]) for t in part])
                res = Step(p, self.cluster, spec).run()
                kept = {r['dir'] for r in read_jsonl(p.validations)}
                for t in res['results']:
                    at = f'runs-data/validate-steps/{a.run_id}/cycle-{k}/step-{n}/{t["task"]}'
                    if t.get('infra_error') or at in kept:          # (kept: the run was killed right after it wrote the row)
                        continue
                    append_jsonl(p.validations, {
                        'tree': tree, 'ckpt': ckpt, 'task_id': t['task_id'], 'task_hash': t['task_hash'],
                        'repeat': self._have_val(tree, t['task_id']) + 1, 'dir': at,
                        'environment_reward': t.get('environment_reward'),
                        'exit_code': t.get('exit_code'), 'verify_exit_code': t.get('verify_exit_code'),
                        'time': utcnow(), 'run': a.run_id, 'cycle': k})
                cyc['steps'].append({'idx': f'step-{n}', 'tasks': res['tasks'], 'commit': ckpt,
                                     **({'infra_errors': m} if (m := sum(1 for t in res['results'] if t.get('infra_error'))) else {})})
                self._save()
        missing = sum(max(0, a.validate_repeats - self._have_val(tree, t)) for t in a.validate_tasks)
        if missing:
            raise AeError(f'cycle {k}: {missing} validation(s) of {ckpt[:12]} are still missing after {EVALUATE_ROUNDS} '
                          'rounds: their sessions ended on infrastructure failures. Run the same command again when the '
                          'model\'s endpoint answers; what is validated is kept')
        if k == 0:
            rep = self._report('validate', ckpt, self.validate_dir / 'reports' / f'cycle-0-{ckpt[:12]}.json')
            cyc.update({'tree': tree, 'scores': scores_of(rep), 'labels': rep.get('labels') if isinstance(rep.get('labels'), dict) else None})

    def _select(self, k: int, cyc: dict) -> None:
        """Cycle k's validation: the checkpoint it began at (A; its results are there) against its branch's tip (B),
        and which of them is kept (select_validation.sh). The next cycle starts from the one that is kept."""
        a, p = self.a, self.p
        A = cyc['a']
        B = cyc.get('b') or gitx.rev(p.plugins, f'refs/heads/{cyc["branch"]}')
        cyc['b'] = B
        self._save()
        ta, tb = self._val_key(A), self._val_key(B)
        reports = self.validate_dir / 'reports'
        # (nothing to run: A was validated as what an earlier cycle kept. Unless the judges are others than then:
        # its results under these judges are missing, and it is validated again, _val_key)
        self._validate(k, cyc, A)
        ra = self._report('validate', A, reports / f'cycle-{k}-A-{A[:12]}.json')
        if ta == tb:
            verdict, rb = 'A', ra
            log(f'cycle {k}: its steps changed nothing a task session sees: nothing to validate; A ({A[:12]}) is kept')
        else:
            self._validate(k, cyc, B)
            rb = self._report('validate', B, reports / f'cycle-{k}-B-{B[:12]}.json')
            r = run([str(self.scripts / 'select_validation.sh'), str(reports / f'cycle-{k}-A-{A[:12]}.json'),
                     str(reports / f'cycle-{k}-B-{B[:12]}.json')], cwd=p.dir, check=False,
                    env={**self._env('validate'), 'AE_A': A, 'AE_B': B, 'AE_CYCLE': str(k)})
            verdict = ((r.stdout or '').strip().splitlines() or [''])[-1].strip()
            if r.returncode != 0 or verdict not in ('A', 'B'):
                raise AeError('select_validation.sh <A\'s report> <B\'s report> must print A or B as its last line '
                              f'(exit {r.returncode}):\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}')
            write_json(reports / f'cycle-{k}-select.json', {'verdict': verdict, 'a': A, 'b': B, 'stdout': r.stdout[-6000:]})
        kept = A if verdict == 'A' else B
        cyc.update({'a_tree': ta, 'b_tree': tb, 'scores': {'A': scores_of(ra), 'B': scores_of(rb)},
                    'labels': rb.get('labels') if isinstance(rb.get('labels'), dict) else None,
                    'kept': verdict, 'kept_commit': kept, 'next': kept, 'validate': 'done'})
        self._save()
        log(f'cycle {k}: the validation keeps {verdict} ({kept[:12]})'
            + ('' if verdict == 'B' else f': the cycle\'s commits are left behind on {cyc["branch"]}') + '; scores A '
            + json.dumps(cyc['scores']['A']) + ', B ' + json.dumps(cyc['scores']['B']))
        digest.build_validation(p)
        start = (self._cycle(0) or {}).get('scores') or {}
        notify.send(p.raw, validate_line(p.id, a.run_id, k, verdict, start, cyc['scores'][verdict], cyc.get('labels')))

    def _outer(self, k: int, cyc: dict) -> None:
        """Cycle k's outer proposer, on the branch of the next cycle, which starts at the checkpoint that was kept."""
        a, p = self.a, self.p
        branch = f'{a.run_id}_cycle-{k + 1}'
        kept = cyc['kept_commit']
        if not gitx.branch_exists(p.plugins, branch):
            gitx.set_branch(p.plugins, branch, kept, '')
        digest.build_history(p)
        digest.build_validation(p)
        mine = [s for s in self.evo['steps'] if s.get('cycle') == k]
        spec = OuterSpec(run_id=a.run_id, cycle=k, ckpt=kept, branch=branch, cycle_steps=a.cycle_steps,
                         dir=self.validate_dir / f'cycle-{k}' / 'outer',
                         facts={'cycle_branch': cyc['branch'], 'a': cyc['a'], 'b': cyc['b'], 'kept': cyc['kept'],
                                'steps': [{'step': f'step-{s["idx"]}', 'reward': s.get('reward'),
                                           'commit': s.get('commit_after') if s.get('commit_after') != s.get('commit_before') else None}
                                          for s in mine],
                                'scores': cyc.get('scores'), 'start_scores': (self._cycle(0) or {}).get('scores')})
        res = Outer(p, self.cluster, spec).run()
        cyc['outer'] = {key: res.get(key) for key in ('status', 'attempts', 'commit', 'error') if res.get(key)}
        cyc['outer'].setdefault('status', 'no commit')
        cyc['outer']['branch'] = branch
        cyc['next'] = gitx.rev(p.plugins, f'refs/heads/{branch}')
        self._save()

    # ------------------------------------------------------------------ compare / evaluate
    def _have(self, ckpt: str, task_id: str) -> int:
        """The results a checkpoint has of a task, as the task is now, from the model of this run's task sessions (a
        row without `model` is the process's own model's)."""
        h = self.hashes[task_id]
        return sum(1 for r in read_jsonl(self.p.evaluations)
                   if r['ckpt'] == ckpt and r['task_id'] == task_id and r.get('task_hash') == h
                   and (r.get('model') or '') == self.model)

    def _evaluate(self, k: int, ckpt: str, entry: dict) -> None:
        """Fill in the (task, repeat) results a checkpoint lacks. A session that ended on an infrastructure failure
        (the model's provider, the host's memory) is no result: it is not kept, and its place is evaluated again, a
        few rounds; when results are still missing then, the run fails and goes on later."""
        a = self.a
        for attempt in range(1, EVALUATE_ROUNDS + 1):
            have = {t: self._have(ckpt, t) for t in a.evaluate_tasks}
            todo = [t for r in range(1, a.evaluate_repeats + 1) for t in a.evaluate_tasks if have[t] < r]
            if not todo:
                if attempt == 1:
                    log(f'c{k}: {ckpt[:12]} has {a.evaluate_repeats} result(s) for every evaluate task already')
                return
            if attempt > 1:
                log(f'c{k}: {len(todo)} evaluation(s) of {ckpt[:12]} again after infrastructure failures (round {attempt})')
                time.sleep(EVALUATE_WAIT * (attempt - 1))
            else:
                log(f'c{k}: evaluating {ckpt[:12]}: {len(todo)} (task, repeat) to run')
            for part in chunks(todo, a.batch_size):
                idx = f'c{k}-{len(entry["steps"]) + 1}'
                spec = StepSpec(run_id=a.run_id, idx=idx, kind='evaluate', ckpt=ckpt,
                                tasks=[TaskRef(t, self.hashes[t]) for t in part], model=self.model)
                res = Step(self.p, self.cluster, spec).run()
                kept = {r['dir'] for r in read_jsonl(self.p.evaluations)}
                for t in res['results']:
                    where = f'runs-data/evaluate-steps/{a.run_id}/step-{idx}/{t["task"]}'
                    if t.get('infra_error') or where in kept:       # (kept: the run was killed right after it wrote the row)
                        continue
                    append_jsonl(self.p.evaluations, {
                        'ckpt': ckpt, **({'model': self.model} if self.model else {}),
                        'task_id': t['task_id'], 'task_hash': t['task_hash'],
                        'repeat': self._have(ckpt, t['task_id']) + 1, 'dir': where,
                        'exit_code': t.get('exit_code'), 'verify_exit_code': t.get('verify_exit_code'),
                        'time': utcnow(), 'run': a.run_id, 'step': f'step-{idx}'})
                entry['steps'].append({'idx': idx, 'tasks': res['tasks'], 'commit': ckpt,
                                       **({'infra_errors': n} if (n := sum(1 for t in res['results'] if t.get('infra_error'))) else {})})
                self._save()
        missing = sum(max(0, a.evaluate_repeats - self._have(ckpt, t)) for t in a.evaluate_tasks)
        if missing:
            raise AeError(f'c{k}: {missing} evaluation(s) of {ckpt[:12]} are still missing after {EVALUATE_ROUNDS} rounds: '
                          'their sessions ended on infrastructure failures. Run the same command again when the model\'s '
                          'endpoint answers; what is evaluated is kept')

    def _env(self, which: str, ckpt: str = '') -> dict:
        """What a verification script is told (reproduce/<run>/verifications/). `which`: the set of tasks a report is
        of, validate or evaluate. AE_RESULTS is that set's results, a row a (task, repeat): the validations are
        keyed by AE_TREE, a checkpoint's task tree (with who judges at its end where the judges are not the ones the
        tasks name: _val_key); the evaluations by AE_CKPT and AE_MODEL, the model of the run's task sessions where it
        is not the process's own (--model-effort-task; else empty): a row's `model`, which a row of the process's own
        model does not have."""
        a, p = self.a, self.p
        val = which == 'validate'
        return {'AE_PROCESS_DIR': str(p.dir), 'AE_RUN_ID': a.run_id, 'AE_SET': which, 'AE_CKPT': ckpt,
                'AE_TREE': self._val_key(ckpt) if val and ckpt else '', 'AE_MODEL': self.model,
                'AE_RESULTS': str(p.validations if val else p.evaluations),
                'AE_TASKS': ','.join(a.validate_tasks if val else a.evaluate_tasks),
                'AE_REPEATS': str(a.validate_repeats if val else a.evaluate_repeats)}

    def _report(self, which: str, ckpt: str, path: Path) -> dict:
        """A checkpoint's report on the validate or the evaluate tasks: what report_verification.sh <ckpt> prints, one
        JSON object. The engine reads nothing of it but `scores` ({kind of task: a number 0..1}) and `labels` ({kind
        of task: how a person calls it}), which it shows; the two scripts that decide read the rest."""
        r = run([str(self.scripts / 'report_verification.sh'), ckpt], cwd=self.p.dir, env=self._env(which, ckpt), check=False)
        if r.returncode != 0:
            raise AeError(f'report_verification.sh {ckpt[:12]} ({which}) failed ({r.returncode}):\n{r.stderr[-3000:]}')
        try:
            rep = json.loads(r.stdout)
            if not isinstance(rep, dict):
                raise ValueError('not an object')
        except ValueError:
            raise AeError(f'report_verification.sh {ckpt[:12]} ({which}) must print one JSON object (the checkpoint\'s '
                          f'metrics):\n{r.stdout[-2000:]}')
        write_json(path, rep)
        return rep

    def _compare(self, k: int, candidate: str | None) -> None:
        """Compare k: the frontier against a candidate (None: only the frontier is evaluated and reported)."""
        p = self.p
        idx = f'c{k}'
        entry = self._find(self.ev['compares'], idx) or {'idx': idx, 'status': 'running', 'frontier_before': p.frontier(),
                                                         'steps': []}
        frontier = entry['frontier_before']
        reports = self.evaluate_dir / 'reports'
        if candidate:
            entry['candidate'] = candidate
        self._put(self.ev['compares'], entry)
        self._save()
        same = bool(candidate) and p.task_tree(candidate) == p.task_tree(frontier)
        if same:
            # nothing a task session sees differs between the two: nothing is evaluated
            entry['compare_result'] = '='
            log(f'{idx}: the candidate is what the frontier is to a task session: nothing to compare; the frontier '
                f'stays {frontier[:12]}')
        else:
            self._evaluate(k, frontier, entry)
            entry['report'] = {frontier: self._report('evaluate', frontier, reports / f'c{k}-{frontier[:12]}.json')}
        if candidate and not same:
            self._evaluate(k, candidate, entry)
            entry['report'][candidate] = self._report('evaluate', candidate, reports / f'c{k}-{candidate[:12]}.json')
            files = [str(reports / f'c{k}-{c[:12]}.json') for c in (frontier, candidate)]
            r = run([str(self.scripts / 'compare_verification.sh'), *files], cwd=p.dir, check=False,
                    env={**self._env('evaluate'), 'AE_FRONTIER': frontier, 'AE_CANDIDATE': candidate})
            verdict = ((r.stdout or '').strip().splitlines() or [''])[-1].strip()
            if r.returncode != 0 or verdict not in ('+', '-'):
                raise AeError('compare_verification.sh <the frontier\'s report> <the candidate\'s report> must print + or - '
                              f'as its last line (exit {r.returncode}):\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}')
            entry['compare_result'] = verdict
            if verdict == '+':
                gitx.set_branch(p.plugins, 'frontier', candidate, frontier)
                log(f'{idx}: + : the frontier moves {frontier[:12]} -> {candidate[:12]}')
            else:
                log(f'{idx}: - : the frontier stays {frontier[:12]} (the branch is kept)')
        elif not candidate:
            log(f'{idx}: the frontier {frontier[:12]} is evaluated: {json.dumps(entry["report"][frontier], ensure_ascii=False)[:600]}')
        entry.update({'frontier_after': p.frontier(), 'status': 'done'})
        self._put(self.ev['compares'], entry)
        self._set(frontier_after=entry['frontier_after'])
        self._save()

    def _evaluate_ckpt(self, k: int, ckpt: str) -> None:
        """A run without evolve tasks that was given a checkpoint (--ckpt): that checkpoint is evaluated and reported
        as the frontier would be. Nothing is compared, and the frontier does not move."""
        p = self.p
        idx = f'c{k}'
        entry = self._find(self.ev['compares'], idx) or {'idx': idx, 'status': 'running', 'ckpt': ckpt,
                                                         'frontier_before': p.frontier(), 'steps': []}
        self._put(self.ev['compares'], entry)
        self._save()
        self._evaluate(k, ckpt, entry)
        entry['report'] = {ckpt: self._report('evaluate', ckpt, self.evaluate_dir / 'reports' / f'c{k}-{ckpt[:12]}.json')}
        log(f'{idx}: {ckpt[:12]} is evaluated (--ckpt; the frontier stays {p.frontier()[:12]}): '
            f'{json.dumps(entry["report"][ckpt], ensure_ascii=False)[:600]}')
        entry.update({'frontier_after': p.frontier(), 'status': 'done'})
        self._put(self.ev['compares'], entry)
        self._set(frontier_after=entry['frontier_after'])
        self._save()


def scores_of(report: dict) -> dict:
    """`scores` of a report: {kind of task: number}, what of it is that."""
    s = report.get('scores')
    return {str(b): v for b, v in s.items() if isinstance(v, (int, float)) and not isinstance(v, bool)} if isinstance(s, dict) else {}
