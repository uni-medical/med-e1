"""git, as the engine uses it on a process's plugins/ repository.

A proposer works in a clone that is the proposer's own (its config, its hooks). The engine takes exactly one
branch back from that clone, with a fetch: upload-pack runs in the clone and nothing else of it does.

A step proposer does not clone the repository itself but a view of it (make_view): the commits of its own cycle,
each without what a step proposer does not see. A commit of the view is another object than the commit it shows, so
the two have different names; what a step proposer commits on the view is brought back onto the repository's own
commit with what was left out put in again (graft).
"""
from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
from pathlib import Path
from typing import Callable

from .util import AeError, run

SAFE = ['-c', 'safe.directory=*']
IDENT = ['-c', 'user.name=ae engine', '-c', 'user.email=engine@ae.local']


def git(repo: Path | str, *args: str, check: bool = True, input: str | None = None) -> str:
    return run(['git', *SAFE, '-C', str(repo), *args], check=check, input=input).stdout.strip()


def rev(repo: Path | str, ref: str) -> str | None:
    p = run(['git', *SAFE, '-C', str(repo), 'rev-parse', '--verify', '--quiet', f'{ref}^{{commit}}'], check=False)
    return p.stdout.strip() or None


def branch_exists(repo: Path, name: str) -> bool:
    return rev(repo, f'refs/heads/{name}') is not None


def set_branch(repo: Path, name: str, sha: str, old: str | None = None) -> None:
    """Create or move refs/heads/<name>; with `old`, only when it still points there ('' = it must not exist)."""
    args = ['update-ref', f'refs/heads/{name}', sha]
    if old is not None:
        args.append(old)
    git(repo, *args)


def is_ancestor(repo: Path, a: str, b: str) -> bool:
    return run(['git', *SAFE, '-C', str(repo), 'merge-base', '--is-ancestor', a, b], check=False).returncode == 0


def count(repo: Path, base: str, tip: str) -> int:
    return int(git(repo, 'rev-list', '--count', f'{base}..{tip}'))


def init_repo(path: Path, message: str) -> str:
    """git init and commit everything in path; returns the commit."""
    path.mkdir(parents=True, exist_ok=True)
    if not (path / '.git').exists():
        git(path, 'init', '-q', '-b', 'master')
    return commit_all(path, message)


def commit_all(path: Path, message: str) -> str:
    git(path, 'add', '-A')
    git(path, *IDENT, 'commit', '-q', '--allow-empty', '-m', message)
    return rev(path, 'HEAD')


def dirty(path: Path) -> bool:
    return bool(git(path, 'status', '--porcelain'))


def checkout(repo: Path, branch: str) -> None:
    """The repository's working tree becomes `branch`, whatever it held (the engine owns that tree)."""
    git(repo, 'checkout', '-q', '-f', branch)
    git(repo, 'reset', '-q', '--hard', branch)
    git(repo, 'clean', '-q', '-fd')


def export(repo: Path, commit: str, dest: Path, strip_history: bool = False, keep: tuple[str, ...] = (),
           drop: tuple[str, ...] = ()) -> None:
    """dest becomes commit's tree (no .git), updated in place: containers and boxes bind it, so the directory stays
    and a file whose content did not change is not touched. `strip_history`: without the plugins' evolution records
    and the tombstones of removed plugins. `drop`: directories of the tree (relative) that are left out. `keep`:
    rsync patterns (relative to dest) that stay as they are."""
    dest = Path(dest)
    tmp = dest.with_name(dest.name + '.new')
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    run(f'git -c safe.directory="*" -C "{repo}" archive --format=tar {commit} | tar -x -C "{tmp}"')
    if strip_history:
        for pattern in ('*/evolutions', 'bundles/*/evolutions'):
            for d in tmp.glob(pattern):
                if d.is_dir() and not d.is_symlink():
                    shutil.rmtree(d)
                    if not any(d.parent.iterdir()):
                        d.parent.rmdir()
    for rel in drop:
        d = tmp / rel
        if d.is_dir() and not d.is_symlink():
            shutil.rmtree(d)
            if not any(d.parent.iterdir()):
                d.parent.rmdir()
    dest.mkdir(parents=True, exist_ok=True)
    excludes = ' '.join(f'--exclude="{k}"' for k in keep)
    run(f'rsync -rlp --checksum --delete {excludes} "{tmp}/" "{dest}/"')
    shutil.rmtree(tmp, ignore_errors=True)


def link_ignored(repo: Path, dest: Path, skip: tuple[str, ...] = ('service-image.tar.zst',)) -> list[str]:
    """The files of repo's working tree that its git ignores (what was built there), hard links in dest at the same
    paths (a copy across disks); `skip`: names left out. Returns their paths."""
    p = run(['git', *SAFE, '-C', str(repo), 'ls-files', '--others', '--ignored', '--exclude-standard', '-z'], check=False)
    res = []
    for rel in sorted(x for x in (p.stdout or '').split('\0') if x):
        src, to = Path(repo) / rel, Path(dest) / rel
        if Path(rel).name in skip or not src.is_file() or src.is_symlink():
            continue
        to.parent.mkdir(parents=True, exist_ok=True)
        if to.exists():
            to.unlink()
        try:
            os.link(src, to)
        except OSError:
            shutil.copy2(src, to)
        res.append(rel)
    return res


def fetch_branch(repo: Path, clone: Path, branch: str) -> str | None:
    """The tip of refs/heads/<branch> of a clone, with its objects brought into repo; None when the clone has no
    such branch. Nothing of repo's branches moves."""
    tmp = f'refs/ae-fetch/{branch}'
    p = run(['git', *SAFE, '-C', str(repo), 'fetch', '-q', '--no-tags', '--no-write-fetch-head', str(clone),
             f'+refs/heads/{branch}:{tmp}'], check=False, env={'GIT_NO_LAZY_FETCH': '1', 'GIT_ALLOW_PROTOCOL': 'file'})
    if p.returncode != 0:
        if 'couldn\'t find remote ref' in (p.stderr or ''):
            return None
        raise AeError(f'fetching {branch} from {clone}: {(p.stderr or p.stdout).strip()[-1500:]}')
    tip = rev(repo, tmp)
    git(repo, 'update-ref', '-d', tmp)
    return tip


def forget_unreachable(repo: Path) -> None:
    """Remove from repo every object no ref reaches: what a fetch brought in and no branch took, a commit its branch
    was taken back from."""
    git(repo, 'reflog', 'expire', '--expire-unreachable=now', '--all')
    git(repo, 'gc', '--quiet', '--prune=now')


def changed_files(repo: Path, base: str, tip: str) -> list[tuple[str, str]]:
    """[(status letter, path)] of what tip changes against base (renames as a delete and an add)."""
    res = []
    for line in git(repo, 'diff', '--no-renames', '--name-status', '-z', base, tip).split('\0'):
        res.append(line)
    items = [x for x in res if x != '']
    return [(items[i], items[i + 1]) for i in range(0, len(items) - 1, 2)]


def listing(repo: Path, commit: str) -> list[tuple[str, str, str, int]]:
    """[(path, mode, content id, size)] of the files of a commit's tree."""
    res = []
    for line in git(repo, 'ls-tree', '-r', '-l', '-z', commit).split('\0'):
        if not line:
            continue
        meta, _, path = line.partition('\t')
        mode, _kind, sha, size = meta.split()
        res.append((path, mode, sha, int(size) if size.isdigit() else 0))
    return res


def show(repo: Path, commit: str, path: str) -> str:
    return run(['git', *SAFE, '-C', str(repo), 'show', f'{commit}:{path}']).stdout


def links(repo: Path, commit: str) -> dict[str, str]:
    """{path: target} of the symlinks of a commit's tree."""
    import re
    paths = [(path, sha) for path, mode, sha, _size in listing(repo, commit) if mode == '120000']
    if not paths:
        return {}
    text = run(['git', *SAFE, '-C', str(repo), 'cat-file', '--batch'], input='\n'.join(sha for _, sha in paths) + '\n').stdout
    targets = dict(re.findall(r'^([0-9a-f]{40}) blob \d+\n(.*)$', text, re.M))
    return {path: targets[sha] for path, sha in paths if sha in targets}


def _blob(target: str) -> str | None:
    import re
    name = target.rsplit('/', 1)[-1]
    return name if '/blobs/' in '/' + target and re.match(r'^[0-9a-f]{64}', name) else None


def blob_links(repo: Path, commit: str) -> set[str]:
    """The blobs a commit's files link to: the targets of its symlinks that name a blob of the store."""
    return {b for b in map(_blob, links(repo, commit).values()) if b}


def all_blob_links(repo: Path) -> set[str]:
    """The blobs that any commit of the repository links to: every ref, the whole history."""
    import re
    out = git(repo, 'log', '--all', '--no-renames', '--format=', '--raw', '--no-abbrev', '-m', '--root')
    shas = set()
    for line in out.splitlines():           # :<old mode> <new mode> <old id> <new id> <status>\t<path>
        parts = line.split(None, 4)
        if line.startswith(':') and len(parts) >= 4 and parts[1] == '120000':
            shas.add(parts[3])
    if not shas:
        return set()
    text = run(['git', *SAFE, '-C', str(repo), 'cat-file', '--batch'], input='\n'.join(sorted(shas)) + '\n').stdout
    return {b for b in map(_blob, re.findall(r'^[0-9a-f]{40} blob \d+\n(.*)$', text, re.M)) if b}


# ---------------------------------------------------------------------- a checkpoint as a role sees it
def task_tree(repo: Path, commit: str, hidden: Callable[[str], bool]) -> str:
    """What a task session sees of a commit, as one name: the files of its tree but those `hidden` names (the step
    proposers' strategy, the evolution records). Two commits with the same task tree are one checkpoint to a task
    session."""
    h = hashlib.sha256()
    for path, mode, sha, _size in listing(repo, commit):
        if not hidden(path):
            h.update(f'{mode} {sha} {path}\0'.encode())
    return h.hexdigest()[:16]


def chain(repo: Path, base: str, tip: str) -> list[str]:
    """base and the commits after it up to tip, in their order (tip descends from base by first parents)."""
    out = git(repo, 'rev-list', '--reverse', '--first-parent', f'{base}..{tip}')
    return [base] + [x for x in out.split('\n') if x]


def _meta(repo: Path, commit: str) -> dict:
    """A commit's author, committer and message, as the environment and the input of `git commit-tree`."""
    f = git(repo, 'show', '-s', '--format=%an%n%ae%n%aI%n%cn%n%ce%n%cI', commit).split('\n')
    env = dict(zip(('GIT_AUTHOR_NAME', 'GIT_AUTHOR_EMAIL', 'GIT_AUTHOR_DATE', 'GIT_COMMITTER_NAME', 'GIT_COMMITTER_EMAIL',
                    'GIT_COMMITTER_DATE'), f))
    message = run(['git', *SAFE, '-C', str(repo), 'show', '-s', '--format=%B', commit]).stdout
    return {'env': env, 'message': message.rstrip('\n') + '\n'}


def _commit_tree(repo: Path, tree: str, parent: str | None, meta: dict, message: str | None = None) -> str:
    args = ['git', *SAFE, '-C', str(repo), 'commit-tree', tree] + (['-p', parent] if parent else [])
    return run(args, env=meta['env'], input=message if message is not None else meta['message']).stdout.strip()


def _edit_tree(repo: Path, commit: str, drop: Callable[[str], bool], put: dict[str, tuple[str, str]],
               text: dict[str, str]) -> str:
    """The tree of `commit` without the files `drop` names, with the entries `put` ({path: (mode, content id)}) and
    with the files `text` ({path: its new text}; the file keeps its mode). Made in the repository's object store,
    with an index of its own: the repository's working tree and index are not touched."""
    with tempfile.TemporaryDirectory(prefix='ae-index.') as tmp:
        env = {'GIT_INDEX_FILE': f'{tmp}/index'}
        g = ['git', *SAFE, '-C', str(repo)]
        run([*g, 'read-tree', commit], env=env)
        files = {path: mode for path, mode, _sha, _size in listing(repo, commit)}
        gone = [path for path in files if drop(path)]
        if gone:
            run([*g, 'update-index', '--force-remove', '-z', '--stdin'], env=env, input='\0'.join(gone) + '\0')
        lines = [f'{mode} {sha}\t{path}' for path, (mode, sha) in sorted(put.items())]
        for path, body in sorted(text.items()):
            sha = run([*g, 'hash-object', '-w', '--stdin'], input=body).stdout.strip()
            lines.append(f'{files.get(path, "100644")} {sha}\t{path}')
        if lines:
            run([*g, 'update-index', '--add', '--index-info'], env=env, input='\n'.join(lines) + '\n')
        return run([*g, 'write-tree'], env=env).stdout.strip()


def make_view(repo: Path, base: str, tip: str, hidden: Callable[[str], bool], translate: Callable[[str], bool],
              root_message: str) -> dict[str, str]:
    """The commits base .. tip as a role sees them: each one's tree without the files `hidden` names, the first a
    commit without parents (what came before base is not in the view). Where a file that `translate` names (an
    evolution record) holds the name of a commit of the chain, the view has the name of that commit's view instead.
    Returns {a commit of the chain: its view}; the views are objects of the repository that no ref reaches (fetch
    one into a repository of its own, then forget_unreachable)."""
    views: dict[str, str] = {}
    parent = None
    for i, c in enumerate(chain(repo, base, tip)):
        text = {}
        if views:
            for path, _mode, _sha, size in listing(repo, c):
                if translate(path) and not hidden(path) and size < 1 << 20:
                    old = show(repo, c, path)
                    new = old
                    for real, view in views.items():
                        new = new.replace(real, view)
                    if new != old:
                        text[path] = new
        tree = _edit_tree(repo, c, hidden, {}, text)
        views[c] = parent = _commit_tree(repo, tree, parent, _meta(repo, c), root_message if i == 0 else None)
    return views


def view_repo(repo: Path, view: str, branch: str, dest: Path) -> None:
    """dest becomes a repository that holds a view commit and its history on `branch`, checked out, and nothing else
    of `repo`: what a step proposer reads as /plugins and clones."""
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    git(dest, 'init', '-q', '-b', branch)
    tmp = 'refs/ae-view/tip'
    git(repo, 'update-ref', tmp, view)
    try:
        run(['git', *SAFE, '-C', str(dest), 'fetch', '-q', '--no-tags', '--no-write-fetch-head', str(repo),
             f'+{tmp}:refs/heads/{branch}', '--update-head-ok'], env={'GIT_NO_LAZY_FETCH': '1', 'GIT_ALLOW_PROTOCOL': 'file'})
    finally:
        git(repo, 'update-ref', '-d', tmp)
    git(dest, 'reset', '-q', '--hard', branch)


def graft(repo: Path, base: str, view_base: str, view_tip: str, hidden: Callable[[str], bool],
          translate: Callable[[str], bool]) -> tuple[str | None, list[str]]:
    """A step proposer's commit `view_tip` on the view `view_base` of `base`, as a commit on base itself: base's tree
    with what the commit changes on its view carried out on it. So what the view left out (`hidden`) is there as base
    has it, and so is every file the commit did not touch; in the files `translate` names that it adds or changes (its
    evolution records) base's name stands where it wrote the view's. Returns (the commit, []), or (None, what is
    wrong): the commit holds a file where the view left one out."""
    mine = [path for path, _m, _s, _z in listing(repo, view_tip) if hidden(path)]
    if mine:
        return None, [f'{path}: not yours to add or change' for path in mine[:20]]
    entries = {path: (mode, sha) for path, mode, sha, _size in listing(repo, view_tip)}
    gone, put, text = set(), {}, {}
    for status, path in changed_files(repo, view_base, view_tip):
        if status == 'D':
            gone.add(path)
            continue
        old = show(repo, view_tip, path) if translate(path) and entries[path][0] != '120000' else ''
        if view_base in old:
            text[path] = old.replace(view_base, base)
        else:
            put[path] = entries[path]
    tree = _edit_tree(repo, base, lambda path: path in gone, put, text)
    return _commit_tree(repo, tree, base, _meta(repo, view_tip)), []


def service_images(repo: Path, commit: str) -> dict[tuple[str, str], str]:
    """{(plugin directory, service): the blob that is its image} of a commit's services."""
    res = {}
    for path, target in links(repo, commit).items():
        parts = path.split('/')
        if len(parts) >= 4 and parts[-1] == 'service-image.tar.zst' and parts[-3] == 'back' and _blob(target):
            res[('/'.join(parts[:-3]), parts[-2])] = _blob(target)
    return res
