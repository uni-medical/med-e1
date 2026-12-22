"""A process: its directories, configs.json, tasks, static plugins and blob store; init_process, new_task,
update_static.

    <AE_ROOT>/processes/<process id>/
        configs.json          process_id, model_effort_task, model_effort_proposer, initial_frontier
        plugins/              the plugins: a git repository (a commit is a checkpoint), blobs/ beside it (not in git;
                              it may be a directory that several processes share)
        raw_resources/        the original sources (ae/rawres.py)
        static-plugins/       <name>/: a git repository each (ae-session, deepseek-harness-docs, a process's own)
        tasks/                evolve-tasks/<bench>/<name>/, validate-tasks/<bench>/<name>/,
                              evaluate-tasks/<bench>/<name>/: a task is kept in one of them
        runs-data/            evolve-steps/<run>/..., validate-steps/<run>/..., evaluate-steps/<run>/...
        reproduce/            init/, run-<i>/{integrate-tasks, verifications, run}/
        public/ datasets/

The models' endpoints and keys are not a process's: they are in <AE_ROOT>/models.yml (ae/models.py).

In plugins/: the branch run-0 is the initial checkpoint; `frontier` points at the best checkpoint so far; the evolve
steps of a run's k-th cycle are on run-<i>_cycle-<k>, which the repository's working tree follows (it is what the
outer proposer reads at /plugins; a step proposer reads a view of it, ae/gitx.py).
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import sys
from pathlib import Path

from . import gitx, models, rawres
from .util import (PROCESSES, RUNTIME, TASK_ID, TASK_TEMPLATE, TEMPLATE, AeError, kebab, log, mount_of, read_json,
                   run, write_json)

sys.path.insert(0, str(RUNTIME / 'lib'))         # the plugin rules are the cluster's too
import aerules  # noqa: E402

# top-level directories of a box where a directory of the host cannot be shown (runtime/bin/ae-box-init: the host's
# own /usr and /etc, what only root enters, what is gone with the session; and a view's own places)
BOX_OWN = ('', 'usr', 'etc', 'bin', 'sbin', 'lib', 'lib32', 'lib64', 'libx32', 'proc', 'sys', 'dev', 'root', 'run', 'tmp',
           'plugins', 'raw_resources', 'tasks', 'task', 'verify', 'runs-data', 'static-plugins')

KINDS = ('evolve', 'validate', 'evaluate')


def tree_hash(root: Path) -> str:
    """The content of a directory (its files' paths and bytes): a task's identity for its evaluation results."""
    h = hashlib.sha256()
    for f in sorted(p for p in Path(root).rglob('*') if p.is_file() and '__pycache__' not in p.parts):
        h.update(str(f.relative_to(root)).encode() + b'\0')
        with open(f, 'rb') as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b''):
                h.update(chunk)
        h.update(b'\0')
    return h.hexdigest()[:16]


class Process:
    def __init__(self, pid: str):
        self.id = kebab(pid, 'process id')
        self.dir = PROCESSES / pid
        self.plugins = self.dir / 'plugins'
        self.blobs = self.plugins / aerules.BLOBS
        self.raw = self.dir / 'raw_resources'
        self.static = self.dir / 'static-plugins'
        self.tasks = self.dir / 'tasks'
        self.reproduce = self.dir / 'reproduce'
        self.runs = self.dir / 'runs-data'
        self.evolve_steps = self.runs / 'evolve-steps'
        self.validate_steps = self.runs / 'validate-steps'
        self.evaluate_steps = self.runs / 'evaluate-steps'
        # one row a validation result: (task tree of a checkpoint, task, repeat) -> where it is. With the validate
        # steps: the outer proposer sees it, no step proposer does
        self.validations = self.validate_steps / 'validations.jsonl'
        # one row an evaluation result: (ckpt, task, repeat) -> where it is. With the evaluate steps: no session sees it
        self.evaluations = self.evaluate_steps / 'evaluations.jsonl'

    # ---- configs
    @property
    def configs(self) -> dict:
        c = read_json(self.dir / 'configs.json')
        if not c:
            raise AeError(f'{self.dir}/configs.json is missing: run init_process first')
        return c

    def model(self, role: str) -> models.Model:
        """The model of a role (task, proposer; outer: the proposer's), with the endpoint that serves it."""
        return models.resolve(self.configs[f'model_effort_{"proposer" if role == "outer" else role}'])

    # ---- tasks
    def task_dir(self, kind: str) -> Path:
        return self.tasks / f'{kind}-tasks'

    def task_path(self, task_id: str) -> tuple[str, Path]:
        """(kind, directory) of a task id; kind is evolve, validate or evaluate."""
        m = TASK_ID.match(task_id)
        if not m:
            raise AeError(f'{task_id!r} is not a task id (task_<bench>_<name>)')
        found = [(k, self.task_dir(k) / m[1] / m[2]) for k in KINDS]
        found = [(k, d) for k, d in found if d.is_dir()]
        if not found:
            raise AeError(f'no task {task_id}: {self.tasks}/<{"|".join(KINDS)}>-tasks/{m[1]}/{m[2]} does not exist')
        if len(found) > 1:
            raise AeError(f'task {task_id} is kept twice: as ' + ' and as '.join(f'a task of {k}-tasks' for k, _ in found))
        return found[0]

    def all_tasks(self) -> dict[str, str]:
        """{task id: kind} of every task of the process."""
        res: dict[str, str] = {}
        for kind in KINDS:
            root = self.task_dir(kind)
            for d in sorted(root.glob('*/*')) if root.is_dir() else []:
                if (d / 'task' / 'TASK.md').is_file():
                    tid = f'task_{d.parent.name}_{d.name}'
                    if tid in res:
                        raise AeError(f'task {tid} is kept twice: in {res[tid]}-tasks and in {kind}-tasks')
                    res[tid] = kind
        return res

    def task_hash(self, task_id: str) -> str:
        return tree_hash(self.task_path(task_id)[1])

    def open_tasks(self, kind: str) -> None:
        """Every task of a kind, its verify/ included, is readable for the proposer that sees that kind (a step
        proposer the evolve tasks, the outer proposer the validate tasks too) whatever modes its author gave it (a
        task session cannot read verify/ because its view does not hold it). By the plain mode bits: they are there
        on every file system."""
        root = self.task_dir(kind)
        if root.is_dir():
            run(['chmod', '-R', 'a+rX', str(root)], check=False)

    # ---- static plugins
    def all_static(self) -> list[str]:
        """The names of the process's static plugins."""
        return [d.name for d in sorted(self.static.iterdir()) if (d / '.git').exists()] if self.static.is_dir() else []

    def static_commit(self, name: str, given: str | None = None) -> str:
        repo = self.static / name
        c = gitx.rev(repo, given or 'refs/heads/master') or (None if given else gitx.rev(repo, 'HEAD'))
        if not c:
            raise AeError(f'static plugin {name}: no commit {given or "master"}')
        return c

    # ---- the plugins repository
    def task_tree(self, commit: str) -> str:
        """What a task session sees of a checkpoint, as one name (ae/gitx.py): validation results belong to it."""
        return gitx.task_tree(self.plugins, commit, aerules.hidden_from_tasks)

    def frontier(self) -> str:
        sha = gitx.rev(self.plugins, 'refs/heads/frontier')
        if not sha:
            raise AeError(f'{self.plugins} has no frontier branch')
        return sha

    def large_dirs(self) -> dict[str, dict]:
        """The directories of a process that may be elsewhere: large, and the same ones for every process that goes
        on from another. They are links to where the large files are, made before the process is initialized. For
        each: `link` (where its link leads; None: it is a directory of the process), `mount` (what is mounted at it;
        None: nothing) and `there` (a directory is there)."""
        return {str(d.relative_to(self.dir)): {'link': os.readlink(d) if d.is_symlink() else None, 'mount': mount_of(d),
                                               'there': d.is_dir()}
                for d in (self.raw, self.dir / 'datasets', self.blobs)}

    def large_problems(self) -> list[str]:
        """What keeps the process from being used: a link that leads to no directory (the disk that holds it is not
        mounted), a blob store linked to a place that a box cannot show."""
        errs = [f'{self.dir / rel} is a link to {d["link"]}, and no directory is there (is the disk that holds it mounted?)'
                for rel, d in self.large_dirs().items() if d['link'] is not None and not d['there']]
        try:
            self.blobs_in_box()
        except AeError as e:
            errs.append(str(e))
        return errs

    def large_line(self) -> str:
        """Where they are, in one line (a run writes it at its start)."""
        said = []
        for rel, d in self.large_dirs().items():
            if d['link'] is not None:
                said.append(f'{rel} -> {d["link"]}' + ('' if d['there'] else ' (not there)'))
            else:
                said.append(f'{rel}: ' + (f'mounted ({d["mount"]})' if d['mount'] else 'in the process'))
        return 'the large directories: ' + '; '.join(said)

    def blobs_in_box(self) -> str:
        """Where a box that shows the plugins repository itself (the proposer's /plugins) has the blob store, so that
        the repository's blobs/ leads to it there too: /plugins/blobs; or, when plugins/blobs is a link of the host,
        the place the link names (nothing can be mounted on a link: the store is put where the link leads)."""
        if not self.blobs.is_symlink():
            return f'/plugins/{aerules.BLOBS}'
        to = os.path.normpath(os.path.join('/plugins', os.readlink(self.blobs)))
        if to.split('/')[1] in BOX_OWN:
            raise AeError(f'{self.blobs} is a link to {os.readlink(self.blobs)}: a box cannot show a directory there '
                          f'(it has a /{to.split("/")[1]} of its own); keep the blob store somewhere else')
        return to

    def drop_blobs(self, names: list[str]) -> list[tuple[str, int]]:
        """Of the blobs a step brought into the store (`names`), remove those that no commit of the repository links
        to: on any branch, in the whole history (a link in an uncommitted file of the working tree counts too). They
        came with a commit that the gate refused or that the step was taken back from, or with a copy that never
        finished. Nothing else in the store is touched: it may be shared with other processes, which this one does
        not know. Returns [(name, bytes)] of what was removed; never raises."""
        gone: list[tuple[str, int]] = []
        names = [n for n in dict.fromkeys(names) if aerules.BLOB_NAME.match(n)]
        if not names:
            return gone
        try:
            linked = gitx.all_blob_links(self.plugins) | aerules.tree_blob_links(self.plugins)
            for name in names:
                for f in (self.blobs / f'.{name}.tmp', self.blobs / name):
                    if f.is_symlink() or not f.exists() or (f.name == name and name in linked):
                        continue
                    size = _size(f)
                    shutil.rmtree(f) if f.is_dir() else f.unlink()
                    gone.append((f.name, size))
        except Exception as e:  # noqa: BLE001  (this never stops a run; what it could not decide, it leaves)
            log(f'blobs: what the step brought into the store could not be checked: {e}')
        if gone:
            short = [re.sub(r'^(\.?[0-9a-f]{12})[0-9a-f]{52}', r'\1*', n) for n, _ in gone]
            log(f'blobs: {len(gone)} that the step brought in and no commit links to removed from the store '
                f'({sum(s for _, s in gone) / 2**20:.1f} MiB): ' + ', '.join(short[:6]) + (' ...' if len(short) > 6 else ''))
        return gone

    def take_blob(self, src: Path, name: str) -> None:
        """A new blob (a file or directory a proposer made) into the store, after checking it is what its name says."""
        if not aerules.BLOB_NAME.match(name) or not aerules.blob_matches(src, name):
            raise AeError(f'blob {name}: its content is not its name')
        target = self.blobs / name
        if target.exists():
            return
        self.blobs.mkdir(parents=True, exist_ok=True)
        tmp = self.blobs / f'.{name}.tmp'
        shutil.rmtree(tmp, ignore_errors=True) if tmp.is_dir() else tmp.unlink(missing_ok=True)
        run(['cp', '-a', '--reflink=auto', str(src), str(tmp)])
        run(['chown', '-R', '0:0', str(tmp)])
        run(['chmod', '-R', 'a+rX,a-w', str(tmp)])
        os.replace(tmp, target)


def _size(path: Path) -> int:
    if not path.is_dir():
        return path.lstat().st_size
    return sum(f.lstat().st_size for f in path.rglob('*') if f.is_file() and not f.is_symlink())


def all_processes() -> list[Process]:
    return [Process(d.name) for d in sorted(PROCESSES.iterdir()) if (d / 'configs.json').exists()] \
        if PROCESSES.is_dir() else []


def _copy_missing(src: Path, dst: Path) -> None:
    """Copy what dst lacks of the tree src (a file dst has stays as it is)."""
    for f in sorted(src.rglob('*')):
        rel = f.relative_to(src)
        target = dst / rel
        if f.is_dir() and not f.is_symlink():
            target.mkdir(parents=True, exist_ok=True)
        elif not target.exists() and not target.is_symlink():
            target.parent.mkdir(parents=True, exist_ok=True)
            if f.name == '.gitkeep':
                continue
            shutil.copy2(f, target, follow_symlinks=False)


def init_process(pid: str, model_task: str, model_proposer: str) -> Process:
    """A new process from the engine's template (engine/process_template). It knows no other process: plugins that
    are to be its start are put into its plugins/ beforehand (a directory, not yet a repository); raw_resources,
    datasets and plugins/blobs may be there already, as links to where the large files are (the same directories
    for every process that goes on from another); init adds what is missing."""
    p = Process(pid)
    if (p.dir / 'configs.json').exists():
        raise AeError(f'{p.dir} is already initialized')
    for spec in (model_task, model_proposer):
        models.parse(spec)
    if (p.plugins / '.git').exists():
        raise AeError(f'{p.plugins} is already a git repository')
    if p.large_problems():
        raise AeError('\n'.join(p.large_problems()))
    p.dir.mkdir(parents=True, exist_ok=True)
    for sub in sorted(TEMPLATE.iterdir()):
        if sub.name == 'static-plugins':
            continue
        if sub.is_dir():
            (p.dir / sub.name).mkdir(exist_ok=True)
            _copy_missing(sub, p.dir / sub.name)
    p.blobs.mkdir(exist_ok=True)
    gi = p.plugins / '.gitignore'
    lines = ['/blobs' if x == '/blobs/' else x for x in (gi.read_text().split('\n') if gi.exists() else [])]
    for pattern in ('/blobs', 'node_modules/'):       # (/blobs, not /blobs/: the store may be a link, which is not a directory to git)
        if pattern not in lines:
            lines.append(pattern)
    gi.write_text('\n'.join(x for x in lines if x) + '\n')
    problems = aerules.check_tree(p.plugins, lambda b: (p.blobs / b).exists(), rawres.ids(p.raw))
    if problems:
        raise AeError(f'{p.plugins} is not a plugins tree the engine accepts:\n' + '\n'.join(problems))
    gitx.git(p.plugins, 'init', '-q', '-b', 'run-0')
    initial = gitx.commit_all(p.plugins, 'run-0: the initial plugins')
    gitx.set_branch(p.plugins, 'frontier', initial)
    p.static.mkdir(exist_ok=True)
    for src in sorted((TEMPLATE / 'static-plugins').iterdir()):
        if src.is_dir() and not (p.static / src.name).exists():
            shutil.copytree(src, p.static / src.name, symlinks=True)
            gitx.init_repo(p.static / src.name, f'static_{src.name} from the engine template')
    for d in (p.evolve_steps, p.validate_steps, p.evaluate_steps, *(p.task_dir(k) for k in KINDS), p.reproduce / 'init'):
        d.mkdir(parents=True, exist_ok=True)
    write_json(p.dir / 'configs.json', {'process_id': pid, 'model_effort_task': model_task,
                                        'model_effort_proposer': model_proposer, 'initial_frontier': initial})
    log(f'process {pid} initialized at {p.dir}; the initial frontier is {initial[:12]} (branch run-0)')
    return p


def new_task(p: Process, kind: str, bench: str, name: str) -> Path:
    """A task directory from the engine's scaffold (engine/task_template), for a person or an integration script."""
    kebab(bench, 'task bench'), kebab(name, 'task name')
    if kind not in KINDS:
        raise AeError(f'kind is one of {", ".join(KINDS)}')
    d = p.task_dir(kind) / bench / name
    if d.exists():
        raise AeError(f'{d} exists')
    shutil.copytree(TASK_TEMPLATE, d)
    return d


def update_static(p: Process) -> list[str]:
    """Bring the process's static plugins that come from the engine's template up to it (one commit each on master;
    runs started afterwards, and runs that go on, use them). Static plugins are assumed not to affect performance, so
    checkpoints stay comparable across the change."""
    changed = []
    for src in sorted((TEMPLATE / 'static-plugins').iterdir()):
        if not src.is_dir():
            continue
        dest = p.static / src.name
        if not dest.exists():
            shutil.copytree(src, dest, symlinks=True)
            gitx.init_repo(dest, f'static_{src.name} from the engine template')
            changed.append(src.name)
            continue
        # (what the plugin's git does not keep stays: a service's image, what was built in the process's copy)
        run(['rsync', '-a', '--delete', '--exclude', '.git', '--exclude', aerules.SERVICE_IMAGE, '--filter', ':- .gitignore',
             f'{src}/', f'{dest}/'])
        if gitx.dirty(dest):
            gitx.commit_all(dest, f'static_{src.name}: update from the engine template')
            changed.append(src.name)
    return changed
