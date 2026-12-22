"""Shared by the proposer's tools in its box (ae-check, ae-blob, ae-deploy, ae-as-task). Standard library and PyYAML.

A proposer's box: /plugins is the plugins repository at the checkpoint (read-only); its working directory is its
clone of it, on the step's branch ($AE_WORKDIR); /opt/ae-blobs is the blob store (read-only), and the clone's blobs/
holds a link into it for every blob the plugins link to, and the new blobs as real files; /raw_resources the raw
resources (read-only).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import aerules

STORE = Path('/opt/ae-blobs')          # the blob store, at a path that stays when the clone is bound over /plugins
RAW = Path('/raw_resources')
PLUGINS = Path('/plugins')


def workdir() -> Path:
    """The proposer's clone: $AE_WORKDIR, else the repository the current directory is in."""
    w = os.environ.get('AE_WORKDIR')
    if not w:
        p = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
        w = p.stdout.strip()
    if not w or not (Path(w) / '.git').exists():
        sys.exit('this is not your clone of the plugins (run it in your working directory)')
    return Path(w)


def has_blob(tree: Path):
    """has_blob(name) for a clone: a new blob of its own, or one of the store."""
    def check(name: str) -> bool:
        f = Path(tree) / aerules.BLOBS / name
        return (f.exists() and not f.is_symlink()) or (STORE / name).exists()
    return check


def farm(tree: Path) -> int:
    """Every blob the tree's plugins link to resolves in the clone: <tree>/blobs/<name> -> the store's. Returns how
    many links were added."""
    d = Path(tree) / aerules.BLOBS
    d.mkdir(exist_ok=True)
    n = 0
    for name in aerules.tree_blob_links(tree):
        f = d / name
        if not f.exists() and not f.is_symlink() and (STORE / name).exists():
            f.symlink_to(STORE / name)
            n += 1
    return n


def plugin_dir(tree: Path, name: str) -> Path:
    """A plugin's directory in the clone from its id (pubmed) or its path."""
    name = name.strip('/')
    for cand in (Path(name), Path(tree) / aerules.rel_of(name)):
        if cand.is_dir() and Path(tree) in (cand.resolve(), *cand.resolve().parents):
            return cand.resolve()
    sys.exit(f'no plugin {name} in {tree} (<name>, bundles/<name> or bundle-<name>)')


def raw_ids() -> list[str] | None:
    try:
        return [e['id'] for e in aerules.raw_index(RAW)]
    except (aerules.RuleError, OSError):
        return None


def git(tree: Path, *args: str, stdin: str | None = None, check: bool = True) -> str:
    return subprocess.run(['git', '-C', str(tree), *args], text=True, capture_output=True, check=check, input=stdin).stdout


def as_task(tree: Path, cmd: list[str], env: dict | None = None, **kw) -> subprocess.CompletedProcess:
    """Run a command where the clone is /plugins, as a task session of the next step will see it: in a user and mount
    namespace of its own, with the working tree bound over /plugins."""
    script = 'mount --bind "$0" /plugins && exec "$@"'
    full = ['unshare', '--user', '--map-root-user', '--mount', '--propagation', 'private', 'sh', '-c', script, str(tree), *cmd]
    return subprocess.run(full, env={**os.environ, **(env or {})}, **kw)
