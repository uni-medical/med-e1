"""Service images: a service's service-image.tar.zst loaded into the host's docker, with the engine's layer on top.

The layer (runtime/layer/install.sh) is what makes any image a member of the cluster: the cluster's users under
their service names (service-proposer, service-task-<x>, with the uids the host gives proposer and task-<x>), each
with the public key of its host user; root's public key; a static sshd. Private keys stay on the host. A task's own
service gets the layer without the users: only root (verify_last) logs in there.

The engine never builds a service's image from its build/: whoever changes a service builds it and saves the tar.
A loaded and layered image is kept in the host's docker under a tag that names the tar's content and the layer's.
"""
from __future__ import annotations

import hashlib
import re
import shlex
import shutil
import tempfile
import threading
from pathlib import Path

from .util import (IMAGE_INDEX, KEYS, RUNTIME, TOOLS, AeError, cluster_users, log, read_json, run, sha256_file, uid_of,
                   write_json)

LAYER = RUNTIME / 'layer'
_lock = threading.Lock()
_tags: dict[str, threading.Lock] = {}        # one load and layering of an image at a time (r2 grills G39)


def _tag_lock(tag: str) -> threading.Lock:
    with _lock:
        return _tags.setdefault(tag, threading.Lock())


def _there(tag: str) -> bool:
    return run(['docker', 'image', 'inspect', tag], check=False).returncode == 0


def layer_users(kind: str) -> str:
    """The users a layer adds, a line each: <name in the service> <uid> <the host user whose key logs in>."""
    if kind == 'task':
        return ''
    return ''.join(f'service-{u} {uid_of(u)} {u}\n' for u in cluster_users())


def layer_hash(kind: str) -> str:
    """What the layer is made of: its script, its users, the public keys, the sshd."""
    parts = [(LAYER / 'install.sh').read_bytes(), layer_users(kind).encode()]
    for f in sorted(KEYS.glob('*.pub')):
        parts.append(f.name.encode() + f.read_bytes())
    db = TOOLS / 'dropbearmulti'
    parts.append(db.read_bytes() if db.exists() else b'no dropbear')
    return hashlib.sha256(b'\0'.join(parts)).hexdigest()[:10]


def _context(kind: str, base: str, dest: Path) -> None:
    for need in (KEYS / 'root.pub', TOOLS / 'dropbearmulti'):
        if not need.exists():
            raise AeError(f'{need} is missing: run install/install.sh')
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(LAYER / 'install.sh', dest / 'install.sh')
    (dest / 'users').write_text(layer_users(kind))
    (dest / 'keys').mkdir()
    for f in sorted(KEYS.glob('*.pub')):
        shutil.copy(f, dest / 'keys' / f.name)
    shutil.copy(TOOLS / 'dropbearmulti', dest / 'dropbearmulti')
    (dest / 'version').write_text(f'{kind} {layer_hash(kind)}\n')
    (dest / 'Dockerfile').write_text(f'FROM {base}\nUSER 0\nCOPY . /tmp/ae-layer/\nRUN ["/bin/sh", "/tmp/ae-layer/install.sh"]\n')


def content_id(tar: Path) -> str:
    """The sha256 of an image tar that is no blob (a task's, a static plugin's), remembered by its path, size and
    time so that a large tar is read once."""
    tar = Path(tar).resolve()
    st = tar.stat()
    key = f'file|{tar}|{st.st_size}|{st.st_mtime_ns}'
    with _lock:
        index = read_json(IMAGE_INDEX, {}) or {}
    if key in index:
        return index[key]
    sha = sha256_file(tar)
    with _lock:
        index = read_json(IMAGE_INDEX, {}) or {}
        index[key] = sha
        write_json(IMAGE_INDEX, index)
    return sha


def tag_of(pid: str, name: str, content: str, kind: str = 'plugin') -> str:
    """The tag of a service's image on the host: it says what the image is made of. `name`: plugin/<service id>,
    static/<service id>, task/<service>."""
    return f'ae/{pid}/{name}:{content[:16]}-{layer_hash(kind)}'.lower()


def ensure(tar: Path, content: str, pid: str, name: str, kind: str = 'plugin') -> str:
    """The image a service runs: its tar (whose content is `content`: a blob's name, a sha256) loaded, the layer
    added. Returns its tag. `kind`: plugin (the cluster's users) or task (root only)."""
    tag, sid = tag_of(pid, name, content, kind), name.split('/', 1)[-1]
    if _there(tag):
        return tag
    # Tasks that start together may need the same image: one of them loads and layers it, the others wait for it and
    # take it as it is then (r2 grills G39)
    with _tag_lock(tag):
        if _there(tag):
            return tag
        if not Path(tar).is_file():
            raise AeError(f'{sid}: its image {tar} does not exist')
        p = run(f'zstd -dc < {shlex.quote(str(tar))} | docker load', check=False, timeout=3600)
        loaded = re.findall(r'Loaded image(?: ID)?: (\S+)', p.stdout or '')
        if p.returncode != 0 or not loaded:
            raise AeError(f'{sid}: {Path(tar).name} does not load as a docker image (docker save <image> | zstd): '
                          f'{((p.stderr or "") + (p.stdout or "")).strip()[-1500:]}')
        with tempfile.TemporaryDirectory(prefix='ae-layer-') as d:
            _context(kind, loaded[-1], Path(d))
            b = run(['docker', 'build', '-q', '-t', tag, d], check=False, timeout=1800)
            if b.returncode != 0:
                if _there(tag):                 # made meanwhile by another engine's process: it is the same image
                    return tag
                raise AeError(f'{sid}: adding the engine\'s layer to its image failed; docker says: '
                              f'{((b.stderr or "") + (b.stdout or "")).strip()[-2000:]}')
        log(f'service image {tag} loaded')
        return tag


def prune(pid: str, keep: set[str]) -> list[str]:
    """Remove from the host the images of a process's plugin services that are not in `keep` (tags). A checkpoint
    that runs again has its images made again from their tars; a task's and a static plugin's images stay (they
    change when a person changes them). Returns the tags removed."""
    p = run(['docker', 'images', '--format', '{{.Repository}}:{{.Tag}}', f'ae/{pid}/plugin/*'], check=False)
    gone = []
    for tag in sorted(set((p.stdout or '').split()) - keep):
        if run(['docker', 'rmi', tag], check=False).returncode == 0:       # (one a container still uses stays)
            gone.append(tag)
    return gone
