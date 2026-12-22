"""A process's raw resources: the original sources of its plugins, and of the engine itself.

    <process>/raw_resources/
        index.json                         [{"id", "status": "可用" | "不可用", "get_idx": <x> | null, "note"}, ...]
        <id>/get_<x>/                      one directory a request (a first get, an update)
            request_human.md               what a person is asked to do
            human_response.md              what they did
            files_checksum                 a line a file of files/: sha256  bytes  path
            files/                         the original files, as they were got

A resource is usable when its status is 可用; its get_idx names the get whose files/ count. Nobody looks inside one
that is not. `note` is a word from the person to the proposers: "human 正在找" while a request is open (the engine
writes that when the request is made); when the person could not get it, why, and what to use instead (a resource
that is 不可用 with another note than "human 正在找" will not come); empty, or anything worth telling, when it is there.
A resource holds no word about plugins: a plugin says which resources it uses (its raw_resources.yml), and the engine
mounts those into the plugin's services.

A proposer has the directory read-only. It asks for a resource (a new one, an update) with its tool
request_raw_resource; the engine makes the get's directory with the request in it, marks the resource and tells the
person (Lark). A resource has one open request at a time: asking again for what is asked for, or for what the person
answered will not come, makes nothing. An update of a usable resource leaves it usable with its current get while the
person works (keep_current, the default), or takes it out of use at once. The person does it, writes
human_response.md, puts the files in, and sets status, get_idx and note.

The engine's own Lark webhook is a raw resource too (lark-webhook: files/lark_webhook). A model endpoint is not: the
endpoints and their keys are in models.yml (ae/models.py), which no session sees.
"""
from __future__ import annotations

import fcntl
import re
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

from .util import KEBAB, RUNTIME, AeError, log, read_json, sha256_file, utcnow, write_json, write_text

sys.path.insert(0, str(RUNTIME / 'lib'))        # reading the resources is the cluster's too
import aerules  # noqa: E402

USABLE = aerules.RAW_USABLE
UNUSABLE = aerules.RAW_UNUSABLE
LOOKING = 'human 正在找'              # index.json's note while a request is open
REQUEST_FIELDS = ('id', 'title', 'source', 'where', 'what_to_do', 'what_goes_in_files', 'purpose')


@contextmanager
def _locked(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    with open(root / '.index.lock', 'w') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def index(root: Path) -> list[dict]:
    """index.json's entries; a missing file is an empty index."""
    try:
        return aerules.raw_index(root)
    except aerules.RuleError as e:
        raise AeError(str(e))


def ids(root: Path) -> list[str]:
    return [e['id'] for e in index(root)]


def files_dir(root: Path, rid: str) -> Path | None:
    """The files/ of a usable resource's current get; None when it is not usable (or its get is not there)."""
    return aerules.raw_files(root, rid, index(root))


def usable(root: Path) -> dict[str, Path]:
    """{id: files/} of every usable resource."""
    index(root)
    return aerules.raw_usable(root)


def _files(files: Path) -> list[Path]:
    return sorted(f for f in Path(files).rglob('*') if f.is_file() and not f.is_symlink())


def seal(root: Path) -> list[str]:
    """Every usable get has its files_checksum: a line a file of files/ (sha256, bytes, path). A get that has none
    gets it now, from its files as the person put them. A get that has one is compared with it by its files' names
    and sizes: a raw resource's files do not change after they are got (an update is a new get). Returns what
    differs, a line a resource."""
    differ = []
    for rid, files in sorted(usable(root).items()):
        f = files.parent / 'files_checksum'
        try:
            now = {q.relative_to(files).as_posix(): q.stat().st_size for q in _files(files)}
            if not f.exists():
                log(f'raw resource {rid}: writing {f.parent.name}/files_checksum ({len(now)} file(s), '
                    f'{sum(now.values()) / 2**20:.0f} MiB)')
                write_text(f, ''.join(f'{sha256_file(files / path)}  {size}  {path}\n' for path, size in now.items()))
                continue
            was = {}
            for line in f.read_text(errors='replace').splitlines():
                parts = line.split('  ', 2)
                if len(parts) == 3 and parts[1].isdigit():
                    was[parts[2]] = int(parts[1])
            if was != now:
                names = sorted(set(was) ^ set(now) | {n for n in set(was) & set(now) if was[n] != now[n]})
                differ.append(f'{rid}: {f.parent.name}/files/ is not what its files_checksum says ({len(names)} file(s): '
                              f'{", ".join(names[:5])}{" ..." if len(names) > 5 else ""}); the files of a get do not '
                              'change: an update is a new get')
        except OSError as e:
            differ.append(f'{rid}: its files could not be read ({e})')
    return differ


def next_get(root: Path, rid: str) -> int:
    nums = [int(m[1]) for d in ((Path(root) / rid).iterdir() if (Path(root) / rid).is_dir() else [])
            if (m := re.match(r'^get_([1-9][0-9]*)$', d.name))]
    return max(nums, default=0) + 1


def request_text(req: dict, get: int, current: int | None = None, kept: bool = False) -> str:
    """request_human.md of a request (the tool's arguments). `current`: the get in use until now, for an update;
    `kept`: it stays in use while the person works."""
    rid = req['id']
    d = f'raw_resources/{rid}/get_{get}'
    scripts = req.get('scripts') or []
    lines = [f'# Request: {req["title"].strip()}', '',
             f'- raw resource: `{rid}`',
             f'- source: {req["source"].strip()}',
             f'- where: {req["where"].strip()}']
    if current is not None:
        lines.append(f'- an update: the files in use now (`get_{current}`) stay in use until you set `get_idx` to `{get}`'
                     if kept else
                     f'- an update: the files in use until now (`get_{current}`) are out of use from now on (the request '
                     'says they must not be used)')
    if (req.get('license') or '').strip():
        lines.append(f'- license: {req["license"].strip()}')
    lines += ['', '## What to do', '', req['what_to_do'].strip(), '',
              '## What goes in files/', '', req['what_goes_in_files'].strip(), '',
              '## What it is for', '', req['purpose'].strip(), '']
    if scripts:
        lines += ['## Scripts', '', 'Written for this request, next to this file; read them before you run them:', '']
        lines += [f'- `{d}/{name}`' for name in scripts] + ['']
    lines += ['## When done', '',
              f'1. Write `{d}/human_response.md`: what you got. Say so if you got it another way or got only part of it.',
              f'2. Put the original files in `{d}/files/`, as you got them: no unpacking, no renaming, no conversion. A '
              'key or token goes in a file that holds only the key. Never a password.',
              f'3. In `raw_resources/index.json`, set this resource\'s `status` to `{USABLE}` and its `get_idx` to '
              f'`{get}`, and its `note` to an empty string, or to what the proposers should know about it.', '',
              '## When it cannot be got', '',
              f'Leave `status` and `get_idx` as they are and write the `note`: why it will not come, and what could be '
              f'used in its place. The proposers read the note; while it says `{LOOKING}` they wait for this resource.', '']
    return '\n'.join(lines)


def check_request(req: dict) -> None:
    """Raises AeError for a request that cannot be made."""
    if not isinstance(req, dict):
        raise AeError('a request is a JSON object')
    if not isinstance(req.get('keep_current', True), bool):
        raise AeError('`keep_current` is true or false')
    for k in REQUEST_FIELDS:
        if not isinstance(req.get(k), str) or not req[k].strip():
            raise AeError(f'`{k}` is missing: a request has {", ".join(REQUEST_FIELDS)}')
    if not KEBAB.match(req['id']) or len(req['id']) > 80:
        raise AeError(f'`id` {req["id"]!r} is not lowercase kebab-case')
    for text in (req['what_to_do'], req['what_goes_in_files']):
        if re.search(r'\bpassword\b', text, re.I) and not re.search(r'\b(no|never|not)\b[^.]*\bpassword', text, re.I):
            raise AeError('a request never asks for a password: a person hands over a key, a token or a file')


def request(root: Path, req: dict, script_dir: Path | None = None, by: str = '') -> dict:
    """Make a request of a person: the resource's next get with request_human.md (and the scripts it names, copied
    from script_dir), index.json's note set to "human 正在找". A new resource is 不可用 until the person has it. An
    update of a usable one leaves it usable with its current get meanwhile (keep_current, the default) or marks it
    不可用 at once (keep_current: false: its files are wrong, its key no longer works). A resource has one open
    request: asking for one that is asked for, or that the person answered will not come, raises AeError.
    Returns {id, get, dir, new, kept}."""
    check_request(req)
    root = Path(root)
    rid = req['id']
    keep = req.get('keep_current', True)
    scripts = []
    for name in req.get('scripts') or []:
        src = (Path(script_dir) / name) if script_dir else None
        if not isinstance(name, str) or '/' in name or name.startswith('.') or src is None or not src.is_file() \
                or src.is_symlink():
            raise AeError(f'script {name!r}: a file name of your requests directory (write the script there first)')
        if src.stat().st_size > 1 << 20:
            raise AeError(f'script {name}: larger than 1 MB')
        scripts.append(name)
    with _locked(root):
        entries = index(root)
        entry = next((e for e in entries if e['id'] == rid), None)
        if entry is not None:
            note = str(entry.get('note') or '').strip()
            last = f'raw_resources/{rid}/get_{next_get(root, rid) - 1}'
            was = read_request(root / rid / f'get_{next_get(root, rid) - 1}')
            asked = f' (asked in {was["by"]})' if was.get('by') else ''
            if note == LOOKING:
                raise AeError(f'`{rid}` is asked for already{asked} and the person is on it: {last}/request_human.md. '
                              'Nothing new is made; build on what is there meanwhile')
            if entry.get('status') != USABLE:
                raise AeError(f'`{rid}` was asked for{asked} and is not coming. The person\'s note: '
                              f'{note or "(none yet)"}. Do not ask for it again; another source is asked for under '
                              'another id')
        get = next_get(root, rid)
        d = root / rid / f'get_{get}'
        (d / 'files').mkdir(parents=True)
        for name in scripts:
            shutil.copyfile(Path(script_dir) / name, d / name)
        kept = entry is not None and bool(keep)
        current = entry.get('get_idx') if entry is not None else None
        write_text(d / 'request_human.md', request_text({**req, 'scripts': scripts}, get, current, kept))
        write_json(d / '.request.json', {'time': utcnow(), 'by': by, 'keep_current': bool(keep),
                                         'request': {k: req.get(k) for k in (*REQUEST_FIELDS, 'license')}, 'scripts': scripts})
        if entry is None:
            entries.append({'id': rid, 'status': UNUSABLE, 'get_idx': None, 'note': LOOKING})
        elif kept:
            entry['note'] = LOOKING                 # (usable with its current get while the person works)
        else:
            entry.update({'status': UNUSABLE, 'get_idx': None, 'note': LOOKING})
        write_json(root / 'index.json', sorted(entries, key=lambda e: e['id']))
    return {'id': rid, 'get': get, 'dir': f'raw_resources/{rid}/get_{get}', 'new': entry is None, 'kept': kept}


def read_request(get_dir: Path) -> dict:
    """What the engine noted of the request that made a get (.request.json); {} when there is none."""
    try:
        data = read_json(get_dir / '.request.json')
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def secrets(root: Path) -> list[tuple[str, str]]:
    """(resource id, text) of what may be keys in the usable resources: no commit may hold one of them."""
    return aerules.raw_secrets(root)


def lark_webhook(root: Path) -> str | None:
    """The address of the person's Lark custom bot: raw resource lark-webhook, files/lark_webhook."""
    d = files_dir(root, 'lark-webhook')
    try:
        url = (d / 'lark_webhook').read_text().strip() if d else ''
    except OSError:
        url = ''
    return url if url.startswith('https://') else None
