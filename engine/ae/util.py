"""Shared by the engine on the host: where things are, naming, subprocesses, JSON files, the host's lock."""
from __future__ import annotations

import datetime as _dt
import fcntl
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

ENGINE = Path(__file__).resolve().parents[1]
AE_ROOT = Path(os.environ.get('AE_ROOT') or ENGINE.parent)
PROCESSES = AE_ROOT / 'processes'
RUNTIME = ENGINE / 'runtime'                       # bound at /opt/ae in every box and service container
TEMPLATE = ENGINE / 'process_template'             # what init_process copies
TASK_TEMPLATE = ENGINE / 'task_template'           # what new_task copies

# the engine's state on the host (install/install.sh makes it): root's, 0700
STATE = Path(os.environ.get('AE_STATE') or '/lib/auto-evolving')
KEYS = STATE / 'keys'                              # one ssh key a cluster user, and root's: <user>, <user>.pub
TOOLS = STATE / 'tools'                            # dropbearmulti: the static sshd of the service containers
CLUSTERS = STATE / 'clusters'                      # a running cluster's files: <project>/
PNPM_STORE = STATE / 'pnpm-store'                  # root's pnpm store (dsh plugin add)
IMAGE_INDEX = STATE / 'service-images.json'        # service image tar -> the tag it was loaded and layered as
LOCK_FILE = Path('/run/auto-evolving.lock')        # one run a host
CGROUP_ROOT = Path('/sys/fs/cgroup/ae')            # a cgroup a box: accounting, and ending all of it at once

# the cluster's users on the host: proposer, task-1 .. task-<MAX_TASK_USERS>, made once by install.sh, each with its
# ssh key. A service container has the same uids under the names service-proposer, service-task-<x>, so a directory
# means the same to both sides. The i-th task of a step is done by task-<i>: a batch has at most MAX_TASK_USERS tasks.
# Who a session is does not decide its network: a run's cluster has as many network slots as sessions run at once,
# and a task takes one that is free (ae/cluster.py)
PROPOSER = 'proposer'
PROPOSER_UID = 2000
MAX_TASK_USERS = 1024
HOLDER_IMAGE = 'ae-holder'                         # a user's network namespace lives in a container of this image
EGRESS_NET = os.environ.get('AE_EGRESS_NETWORK', 'container-net')    # the way out: an ordinary docker bridge
POOL = '10.231.0.0/16'                             # the cluster's own (internal) networks are carved out of this
SYSTEM_PATH = '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin'

KEBAB = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
TASK_ID = re.compile(r'^task_([a-z0-9]+(?:-[a-z0-9]+)*)_([a-z0-9]+(?:-[a-z0-9]+)*)$')   # task_<bench>_<name>
RUN_ID = re.compile(r'^run-[1-9][0-9]*$')


def task_user(x: int) -> str:
    return f'task-{x}'


def uid_of(user: str) -> int:
    """The fixed uid of a cluster user: proposer 2000, task-<x> 2000+x."""
    if user == PROPOSER:
        return PROPOSER_UID
    m = re.match(r'^task-([1-9][0-9]*)$', user)
    if not m or int(m[1]) > MAX_TASK_USERS:
        raise AeError(f'{user!r} is not a cluster user')
    return PROPOSER_UID + int(m[1])


def cluster_users() -> list[str]:
    return [PROPOSER] + [task_user(x) for x in range(1, MAX_TASK_USERS + 1)]


class AeError(Exception):
    """An error the engine reports to the human as it is (no traceback)."""


SECRET = re.compile(r'([A-Za-z0-9_]*(?:API_KEY|TOKEN|SECRET)[A-Za-z0-9_]*)=\S+')


def redact(text: str) -> str:
    """Text without the values of keys passed as NAME=value."""
    return SECRET.sub(r'\1=***', text)


LOG_FILES: list = []         # files that also get every log line (a run's reproduce/<run>/run/run.log)


def log(msg: str) -> None:
    ts = _dt.datetime.now().strftime('%H:%M:%S')
    line = f'[ae {ts}] {msg}'
    print(line, file=sys.stderr, flush=True)
    for f in LOG_FILES:
        f.write(line + '\n')
        f.flush()


def system_path() -> str:
    """A PATH with the host's own directories first: the engine runs with the host's python and tools whatever the
    caller's shell puts first (a conda)."""
    first = SYSTEM_PATH.split(':')
    rest = [d for d in os.environ.get('PATH', '').split(':') if d and d not in first]
    return ':'.join(first + rest)


def utcnow() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def stamp() -> str:
    """A UTC instant usable in a file name: 20261014T102305Z."""
    return _dt.datetime.now(_dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')


def kebab(name: str, what: str = 'name') -> str:
    if not KEBAB.match(name or ''):
        raise AeError(f'{what} {name!r} is not lowercase kebab-case')
    return name


def run(cmd: Sequence[str] | str, *, check: bool = True, input: str | bytes | None = None,
        env: Mapping[str, str] | None = None, env_exact: bool = False, cwd: str | Path | None = None,
        timeout: float | None = None) -> subprocess.CompletedProcess:
    """Run a command and capture its output as text. Raises AeError when it fails and `check`. `env` is added to the
    engine's environment, or is all of it (`env_exact`)."""
    if isinstance(cmd, str):
        cmd = ['bash', '-c', cmd]
    full_env = None
    if env is not None:
        full_env = {} if env_exact else dict(os.environ)
        full_env.update(env)
    try:
        p = subprocess.run(list(map(str, cmd)), input=input, env=full_env, cwd=cwd, timeout=timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=not isinstance(input, bytes))
    except subprocess.TimeoutExpired as e:
        raise AeError(redact(f'timed out after {timeout}s: {shlex.join(map(str, cmd))}')) from e
    if check and p.returncode != 0:
        detail = '\n'.join(x for x in ((p.stdout or '').strip()[-2000:], (p.stderr or '').strip()[-4000:]) if x)
        raise AeError(redact(f'command failed ({p.returncode}): {shlex.join(map(str, cmd))}\n{detail}'))
    return p


def out(cmd: Sequence[str] | str, **kw: Any) -> str:
    return run(cmd, **kw).stdout.strip()


def read_json(path: Path | str, default: Any = None) -> Any:
    try:
        return json.loads(Path(path).read_text())
    except FileNotFoundError:
        return default


def write_text(path: Path | str, text: str, mode: int = 0o644) -> None:
    """Write a file at once (a rename over the target): a reader never sees half of it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f'.{path.name}.')
    with os.fdopen(fd, 'w') as f:
        f.write(text)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def write_json(path: Path | str, data: Any, mode: int = 0o644) -> None:
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + '\n', mode)


def append_jsonl(path: Path | str, row: Mapping[str, Any]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')


def read_jsonl(path: Path | str) -> list[dict]:
    try:
        # split on \n only: str.splitlines() also splits inside JSON strings, at U+2028 and its like
        return [json.loads(line) for line in Path(path).read_text().split('\n') if line.strip()]
    except FileNotFoundError:
        return []


def chunks(items: Sequence[Any], n: int) -> Iterable[Sequence[Any]]:
    for i in range(0, len(items), n):
        yield items[i:i + n]


def free_name(path: Path) -> Path:
    """`path`, or `path` with a number after it: a name nothing has yet."""
    path, n = Path(path), 1
    while path.with_name(path.name + (f'-{n}' if n > 1 else '')).exists():
        n += 1
    return path.with_name(path.name + (f'-{n}' if n > 1 else ''))


def mount_of(path: Path | str) -> str | None:
    """What is mounted at this very path, as findmnt writes it (`/dev/vdc[/albicocca_blobs]`: the directory
    /albicocca_blobs of the file system on /dev/vdc); None when the path is not a mount point."""
    here, found = os.path.realpath(path), None            # (the kernel lists mount points by their real paths)
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        left, _, right = line.partition(' - ')
        f, r = left.split(), right.split()
        if len(f) >= 5 and len(r) >= 2 and f[4].replace('\\040', ' ') == here:
            root = f[3].replace('\\040', ' ')
            found = r[1] + (f'[{root}]' if root != '/' else '')        # (the last one is the one that shows)
    return found


def sha256_file(path: Path | str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


class GlobalLock:
    """One run a host: an exclusive lock on /run/auto-evolving.lock, held while a run works. A run that is started
    after another one ends at once with an error; the one that runs is not disturbed. Who holds the lock already
    and starts runs under it (the engine's test: several runs in a row) hands its open lock on as $AE_LOCK_FD."""

    def __init__(self, what: str):
        self.what = what
        self.fd: int | None = None

    @staticmethod
    def _handed_on() -> bool:
        """Is $AE_LOCK_FD the lock file, open and locked by who started this run?"""
        fd = os.environ.get('AE_LOCK_FD') or ''
        try:
            if not fd.isdigit() or os.fstat(int(fd)).st_ino != os.stat(LOCK_FILE).st_ino:
                return False
            fcntl.flock(int(fd), fcntl.LOCK_EX | fcntl.LOCK_NB)        # (the same open file: it has the lock already)
            return True
        except OSError:
            return False

    def __enter__(self) -> 'GlobalLock':
        if self._handed_on():
            return self
        self.fd = os.open(LOCK_FILE, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            holder = Path(LOCK_FILE).read_text().strip()
            os.close(self.fd)
            self.fd = None
            raise AeError(f'another run holds this host ({LOCK_FILE}): {holder}')
        os.ftruncate(self.fd, 0)
        os.write(self.fd, f'{self.what} pid={os.getpid()} since={utcnow()}\n'.encode())
        return self

    def __exit__(self, *exc: Any) -> None:
        if self.fd is not None:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
            os.close(self.fd)


def versions() -> dict[str, str]:
    """install/versions.env: what install.sh installs (NODE_VERSION, DSH_VERSION)."""
    res = {}
    for line in (ENGINE / 'install/versions.env').read_text().splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            k, _, v = line.partition('=')
            res[k.strip()] = v.strip()
    return res


def host_problems() -> list[str]:
    """What install/install.sh has not put on this host, or what changed since: the cluster's users and their
    subordinate ids, their keys, the programs the boxes run, the holder image, the rule that keeps the cluster's
    networks from opening connections to the host."""
    import pwd
    import shutil
    res = []
    missing = []
    for u in cluster_users():
        try:
            if pwd.getpwnam(u).pw_uid != uid_of(u):
                res.append(f'user {u} does not have uid {uid_of(u)}')
        except KeyError:
            missing.append(u)
    if missing:
        res.append(f'{len(missing)} cluster user(s) are missing ({missing[0]} ...)')
    for f in ('/etc/subuid', '/etc/subgid'):
        ranges = {}
        for line in (Path(f).read_text() if Path(f).exists() else '').splitlines():
            parts = line.split(':')
            if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
                ranges.setdefault(parts[0], (int(parts[1]), int(parts[2])))
        if not all(u in ranges for u in cluster_users()):
            res.append(f'{f} lacks the cluster users (rootless docker)')
            continue
        spans = sorted(ranges.values())
        if any(a[0] + a[1] > b[0] for a, b in zip(spans, spans[1:])):
            res.append(f'{f}: two ranges of subordinate ids overlap (rootless docker)')
    if not all((KEYS / u).exists() and (KEYS / f'{u}.pub').exists() for u in ['root'] + cluster_users()):
        res.append(f'ssh keys are missing in {KEYS}')
    for prog in ('dsh', 'node', 'git', 'rsync', 'zstd', 'nsenter', 'unshare', 'setpriv', 'iptables', 'docker',
                 'rootlesskit', 'slirp4netns', 'newuidmap', 'dockerd-rootless.sh'):
        if not shutil.which(prog, path=SYSTEM_PATH):
            res.append(f'{prog} is not installed')
    want = versions().get('DSH_VERSION')
    have = subprocess.run(['dsh', '--version'], capture_output=True, text=True, env={**os.environ, 'PATH': SYSTEM_PATH})
    if have.returncode == 0 and want and have.stdout.strip() != want:
        res.append(f'dsh is {have.stdout.strip()}; the engine is verified with {want}')
    if not (TOOLS / 'dropbearmulti').exists():
        res.append(f'{TOOLS}/dropbearmulti is missing')
    for f in ('/etc/gitconfig', '/etc/ssh/ssh_config.d', '/dev/net/tun'):       # a box binds its own over the first two
        if not Path(f).exists():
            res.append(f'{f} is missing')
    rule = ['-s', POOL, '-m', 'conntrack', '--ctstate', 'NEW', '-m', 'comment', '--comment', 'auto-evolving', '-j', 'DROP']
    if subprocess.run(['iptables', '-w', '-C', 'INPUT', *rule], capture_output=True).returncode != 0:
        res.append(f'the INPUT rule that drops new connections from {POOL} to the host is missing')
    if subprocess.run(['docker', 'image', 'inspect', HOLDER_IMAGE], capture_output=True).returncode != 0:
        res.append(f'the image {HOLDER_IMAGE} is missing')
    if subprocess.run(['docker', 'network', 'inspect', EGRESS_NET], capture_output=True).returncode != 0:
        res.append(f'the docker network {EGRESS_NET} (the cluster\'s way out) is missing')
    return res
