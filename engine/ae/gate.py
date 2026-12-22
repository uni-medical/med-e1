"""The gate: what a proposer's commit must be before it becomes the next checkpoint.

A step proposer's commit (check). It comes to the gate as a commit of the repository: what the proposer committed on
its view, put onto the checkpoint with what the view left out (ae/gitx.py graft).

  - one commit on the commit the step started from, and nothing else changed than plugins: nothing under bundles/
    (the strategy the step proposers work by is not theirs to change), and the strategy is still there;
  - the plugin rules (runtime/lib/aerules.py): only what the commit brings in counts, a problem the checkpoint
    already had is not the proposer's;
  - no file over 10 MB in git (large files are blobs);
  - the evolution records only grew, and every plugin the commit changes has this step's record;
  - no key of a raw resource or of a model endpoint is in the commit;
  - every service image the commit changes loads and takes the engine's layer;
  - the dsh profile of a task session composes with the commit's plugins.

The outer proposer's commit (check_outer):

  - one commit on the checkpoint the next cycle starts from;
  - it changes prompt files of the strategy (bundles/evolve-proposer/prompts/*.md) and nothing else, and at least
    one is left;
  - it has its record, bundles/evolve-proposer/evolutions/<run>/cycle-<k>/outer.md, in which every modification
    names the evolve steps it rests on; no earlier record changed;
  - nothing of a validation task is in what it adds: no passage of one, no name of one, not where the tasks come from
    (reproduce/<run>/verifications/forbidden_terms.txt, a term a line: known to the engine alone), and the strategy
    names no kind of task; no key;
  - the prompt files are templates a step proposer's prompt can be made of.

`ae-check` runs the same rules in the proposer's box before it commits. Each problem is a line the proposer can act
on: a second proposer gets them.
"""
from __future__ import annotations

import sys
from pathlib import Path

from . import gitx, images, models, rawres
from .util import PROPOSER, RUNTIME, AeError

sys.path.insert(0, str(RUNTIME / 'lib'))
import aerules  # noqa: E402


def shape(repo: Path, base: str, tip: str) -> str | None:
    """Is tip one commit on base? What is wrong, or None."""
    if not gitx.is_ancestor(repo, base, tip):
        return f'your branch ({tip[:12]}) does not descend from the commit you started from ({base[:12]})'
    n = gitx.count(repo, base, tip)
    if n != 1:
        return (f'{n} commits on top of {base[:12]}: a step is one commit (fold them: git reset --soft {base[:12]} && '
                'git commit, or git commit --amend)')
    return None


def tree_problems(p, tree: Path, commit: str) -> list[str]:
    """The plugin rules on a commit's tree (exported at `tree`), and its files that are too large for git."""
    res = aerules.check_tree(tree, lambda b: (p.blobs / b).exists(), rawres.ids(p.raw))
    for path, mode, _sha, size in gitx.listing(p.plugins, commit):
        if mode != '120000' and size > aerules.GIT_FILE_LIMIT:
            res.append(f'{path}: {size >> 20} MB in git: a large file is a blob (`ae-blob add {path}`)')
    return res


def record_problems(p, base: str, tip: str, run_step: str) -> list[str]:
    before = aerules.records((path, sha) for path, _m, sha, _s in gitx.listing(p.plugins, base))
    after = aerules.records((path, sha) for path, _m, sha, _s in gitx.listing(p.plugins, tip))
    changed = gitx.changed_files(p.plugins, base, tip)
    added = {path: gitx.show(p.plugins, tip, path) for status, path in changed
             if status == 'A' and aerules.RECORD.match(path)}
    return aerules.check_records(before, after) \
        + aerules.check_step_records([path for _status, path in changed], added, run_step, base)


def secret_problems(p, base: str, tip: str) -> list[str]:
    """No key of a raw resource is in what the commit adds (a plugin's service reads a key where the engine mounts
    it), and no key of a model endpoint (no plugin has one)."""
    keys, model_keys = rawres.secrets(p.raw), models.secrets()
    if not keys and not model_keys:
        return []
    diff = gitx.git(p.plugins, 'diff', '--no-color', '--text', base, tip)
    added = '\n'.join(line[1:] for line in diff.split('\n') if line.startswith('+') and not line.startswith('+++'))
    return aerules.secret_problems(added, keys) + [f'what you add holds {what}: no commit holds a key'
                                                    for what, key in model_keys if key in added]


def image_problems(p, base_tree: Path, tip_tree: Path) -> list[str]:
    old = {sid: v['blob'] for sid, v in aerules.service_map(base_tree).items()}
    res = []
    for sid, v in aerules.service_map(tip_tree).items():
        if v['blob'] and old.get(sid) != v['blob']:
            try:
                images.ensure(p.blobs / v['blob'], v['blob'], p.id, f'plugin/{sid}', 'plugin')
            except AeError as e:
                res.append(f'service {sid}: {e}')
    return res


def compose_problems(cluster, tip_tree: Path) -> list[str]:
    """Does a task session's dsh profile compose with the commit's plugins? In a box of root's, with the commit as
    /plugins."""
    binds = [[str(tip_tree), '/plugins', 'ro'], [str(cluster.p.blobs), f'/plugins/{aerules.BLOBS}', 'ro'],
             [str(cluster.static_dir), '/static-plugins', 'ro']]
    res = []
    with cluster.box('gate', PROPOSER, binds, net=PROPOSER) as box:
        for role in ('task',):          # (no plugin of the tree is in another role's profile)
            r = box.run(['/opt/ae/bin/ae-profile', role, f'gate-{role}', '--check'], env={'DSH_HOME': f'/tmp/gate-{role}'},
                        check=False, timeout=900)
            if r.returncode != 0:
                res.append(f'the dsh profile of a {role} session does not compose with your plugins (`ae-check '
                           f'--compose` shows the same):\n' + ((r.stdout or '') + (r.stderr or '')).strip()[-2500:])
    return res


def check(p, cluster, base: str, tip: str, run_step: str) -> list[str]:
    """The problems of a proposer's commit `tip` on `base` ([]: it is the next checkpoint). The new blobs it links to
    are in the store already (ae/step.py takes them in first)."""
    problem = shape(p.plugins, base, tip)
    if problem:
        return [problem]
    work = cluster.dir / 'gate'
    base_tree, tip_tree = work / 'base', work / 'tip'
    for commit, tree in ((base, base_tree), (tip, tip_tree)):
        gitx.export(p.plugins, commit, tree, keep=('/' + aerules.BLOBS,))
        (tree / aerules.BLOBS).mkdir(exist_ok=True)

    def norm(items: list[str], tree: Path) -> list[str]:
        return [x.replace(str(tree), '<tree>') for x in items]
    had = set(norm(tree_problems(p, base_tree, base), base_tree))
    problems = [x for x in norm(tree_problems(p, tip_tree, tip), tip_tree) if x not in had]
    problems += aerules.step_proposer_reach(path for _status, path in gitx.changed_files(p.plugins, base, tip))
    problems += aerules.check_strategy(tip_tree)
    problems += record_problems(p, base, tip, run_step)
    problems += secret_problems(p, base, tip)
    if problems:
        return problems
    problems = image_problems(p, base_tree, tip_tree)
    if problems:
        return problems
    return compose_problems(cluster, tip_tree)


def strategy_problems(cluster, tip_tree: Path) -> list[str]:
    """Are the strategy's prompt files templates a step proposer's prompt can be made of? In a box of root's, with
    static_ae-session's own renderer."""
    binds = [[str(tip_tree / aerules.STRATEGY_PROMPTS), '/strategy', 'ro'], [str(cluster.static_dir), '/static-plugins', 'ro']]
    with cluster.box('gate', PROPOSER, binds, net=PROPOSER) as box:
        r = box.run(['/opt/ae/bin/ae-strategy-check', '/strategy'], check=False, timeout=300)
    if r.returncode != 0:
        return [x for x in ((r.stdout or '') + (r.stderr or '')).strip().split('\n') if x.strip()][-20:] \
            or ['the prompt files of the strategy could not be checked']
    return []


def forbidden_terms(p, run_id: str) -> list[str]:
    """What names where the tasks come from (a data set, a paper, a marker): reproduce/<run>/verifications/
    forbidden_terms.txt, a term a line. The people who integrate the tasks write it; no session sees it."""
    f = p.reproduce / run_id / 'verifications' / 'forbidden_terms.txt'
    try:
        return [x.strip() for x in f.read_text().split('\n') if x.strip() and not x.startswith('#')]
    except OSError:
        return []


def check_outer(p, cluster, base: str, tip: str, run_cycle: str) -> list[str]:
    """The problems of the outer proposer's commit `tip` on `base` ([]: the next cycle starts from it)."""
    problem = shape(p.plugins, base, tip)
    if problem:
        return [problem]
    changed = gitx.changed_files(p.plugins, base, tip)
    added = {path: gitx.show(p.plugins, tip, path) for status, path in changed
             if status == 'A' and aerules.RECORD.match(path)}
    problems = aerules.check_outer_change([path for _status, path in changed], added, run_cycle, base)
    before = aerules.records((path, sha) for path, _m, sha, _s in gitx.listing(p.plugins, base))
    after = aerules.records((path, sha) for path, _m, sha, _s in gitx.listing(p.plugins, tip))
    problems += aerules.check_records(before, after)
    work = cluster.dir / 'gate'
    tip_tree = work / 'tip'
    gitx.export(p.plugins, tip, tip_tree, keep=('/' + aerules.BLOBS,))
    problems += aerules.check_strategy(tip_tree)
    problems += secret_problems(p, base, tip)
    if problems:
        return problems
    diff = gitx.git(p.plugins, 'diff', '--no-color', '--text', base, tip, '--', aerules.STRATEGY_PROMPTS)
    strategy = '\n'.join(line[1:] for line in diff.split('\n') if line.startswith('+') and not line.startswith('+++'))
    record = added.get(f'{aerules.PROPOSER_BUNDLE}/{aerules.EVOLUTIONS}/{run_cycle}/{aerules.OUTER_RECORD_NAME}', '')
    marks = aerules.validation_marks(p.task_dir('validate'), p.task_dir('evolve'))
    problems = aerules.validation_leaks(strategy, record, marks, forbidden_terms(p, run_cycle.split('/')[0]))
    if problems:
        return problems
    return strategy_problems(cluster, tip_tree)
