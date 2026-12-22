"""What the engine requires of a plugins tree: one set of rules, applied by the engine on the host (the service map
of a checkpoint, the gate on a proposer's commit) and by ae-check, ae-blob and ae-deploy in a proposer's box. A tree
that passes there passes on the host.

The tree (a checkpoint, a proposer's clone):
  <name>/              a plugin, id <name>           (dataset-<name>: a plugin that is a dataset and how to use it)
  bundles/evolve-proposer/   the step proposers' strategy: prompts/*.md, and evolutions/run-<i>/cycle-<k>/outer.md,
                       the records of the outer proposer, who alone changes it. Not in a step proposer's clone, not
                       in what a task session sees
  blobs/               the blob store (not in git)

A plugin:
  package.json, cordis.patch.yml     what makes it installable into a dsh profile (a plugin may have neither)
  skills/<name>/SKILL.md             a skill; its header must load in dsh
  assets/                            its files; large ones are links to blobs
  back/<service>/                    a service: build/Dockerfile, service-image.tar.zst (a blob link),
                                     run_service.sh, service.yml (cpus, mem_limit, mem_request, ports)
  raw_resources.yml                  the raw resources it uses, and which of them its services get mounted
  evolutions/run-<i>/step-<j>/proposer.md    its history: only ever added to

A service's id is <plugin id>_<service>: its container's name and host name in the cluster.
A blob is blobs/<sha256><ext> (a file) or blobs/<sha256>.d (a directory): named by its content, never changed; a
plugin holds a relative symlink to it.

Standard library and PyYAML only.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Iterable

BLOBS = 'blobs'
BUNDLES_DIR = 'bundles'
BUNDLE_PREFIX = 'bundle-'
# the step proposers' strategy: prompts/*.md, the second part of a step proposer's system prompt, and the records of
# those who changed it. Only the outer proposer changes it; no session installs it, a task session and a step
# proposer do not see it
PROPOSER_BUNDLE = f'{BUNDLES_DIR}/evolve-proposer'
STRATEGY_PROMPTS = f'{PROPOSER_BUNDLE}/prompts'
ROLES = ('task', 'proposer', 'outer')
KEBAB = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
BLOB_NAME = re.compile(r'^[0-9a-f]{64}(\.[A-Za-z0-9]{1,10}){0,3}$')
DIR_BLOB_EXT = '.d'
GIT_FILE_LIMIT = 10 << 20            # a larger file is a blob
SERVICE_IMAGE = 'service-image.tar.zst'
SERVICE_SCRIPT = 'run_service.sh'
SERVICE_YML = 'service.yml'
SERVICE_REQUIRED = ('cpus', 'mem_limit', 'mem_request', 'ports')
SERVICE_OPTIONAL = ('environment', 'shm_size')
RAW_DECL = 'raw_resources.yml'
EVOLUTIONS = 'evolutions'
RECORD_NAME = 'proposer.md'
OUTER_RECORD_NAME = 'outer.md'          # the outer proposer's record of a change to the strategy
RECORD_KEYS = ('time', 'proposer session id', 'modified plugins', 'commit_before')
SKILL_NAME = KEBAB
SIZE = re.compile(r'^(\d+(?:\.\d+)?)\s*([kmgt]?)i?b?$', re.I)
RUN_STEP = re.compile(r'^run-[1-9][0-9]*/step-[1-9][0-9]*$')
RUN_CYCLE = re.compile(r'^run-[1-9][0-9]*/cycle-[1-9][0-9]*$')

SERVICE_HINT = ('a service is back/<service>/ with build/Dockerfile, service-image.tar.zst (a blob link: docker save '
                '<image> | zstd > service-image.tar.zst, then `ae-blob add` it), run_service.sh and service.yml '
                '(cpus, mem_limit, mem_request, ports)')
SKILL_HINT = ('a skill is skills/<name>/SKILL.md that starts with a YAML header between two `---` lines, with `name` '
              '(its directory\'s name) and `description`; the write_skill tool writes one that always loads')
RECORD_HINT = (f'an evolution record is <plugin>/{EVOLUTIONS}/run-<i>/step-<j>/{RECORD_NAME} with a YAML header of '
               f'{", ".join(RECORD_KEYS)}; the write_evolution_record tool writes it')
RAW_HINT = (f'{RAW_DECL} is a list of entries {{id: <a raw resource of /raw_resources/index.json>, mount: true|false, '
            'note: <what the plugin does with it>}; mount: true gives every service of the plugin the resource\'s '
            'files, read-only, at /raw_resources/<id>/')


class RuleError(ValueError):
    pass


# ---------------------------------------------------------------------- the tree
def plugin_id(rel: str) -> str:
    """The id of a plugin directory given relative to the plugins root."""
    parts = PurePosixPath(rel).parts
    if len(parts) == 2 and parts[0] == BUNDLES_DIR:
        return BUNDLE_PREFIX + parts[1]
    if len(parts) == 1 and parts[0] not in (BUNDLES_DIR, BLOBS):
        return parts[0]
    raise RuleError(f'{rel} is not a plugin directory (<name> or {BUNDLES_DIR}/<name>)')


def rel_of(pid: str) -> str:
    """The directory of a plugin id, relative to the plugins root; a relative path stays as it is."""
    if '/' in pid:
        return pid.strip('/')
    if pid.startswith(BUNDLE_PREFIX):
        return f'{BUNDLES_DIR}/{pid[len(BUNDLE_PREFIX):]}'
    return pid


def plugin_dirs(root: Path) -> list[str]:
    """The plugin directories of a tree, relative to it, sorted."""
    res = []
    root = Path(root)
    for d in sorted(root.iterdir()) if root.is_dir() else []:
        if not d.is_dir() or d.is_symlink() or d.name.startswith('.') or d.name in (BLOBS, 'node_modules'):
            continue
        if d.name == BUNDLES_DIR:
            res += [f'{BUNDLES_DIR}/{s.name}' for s in sorted(d.iterdir())
                    if s.is_dir() and not s.is_symlink() and not s.name.startswith('.')]
        else:
            res.append(d.name)
    return res


def plugin_of(path: str) -> str | None:
    """The plugin directory (relative) a file of the tree belongs to; None for a file outside every plugin."""
    parts = PurePosixPath(path).parts
    if len(parts) >= 3 and parts[0] == BUNDLES_DIR:
        return f'{BUNDLES_DIR}/{parts[1]}'
    if len(parts) >= 2 and parts[0] not in (BUNDLES_DIR, BLOBS) and not parts[0].startswith('.'):
        return parts[0]
    return None


def installable(plugin_root: Path) -> bool:
    return (Path(plugin_root) / 'package.json').is_file()


def is_tombstone(plugin_root: Path) -> bool:
    """A removed plugin: its directory keeps its evolutions/ and nothing else."""
    root = Path(plugin_root)
    return root.is_dir() and [e.name for e in root.iterdir()] == [EVOLUTIONS]


def task_plugins(root: Path) -> list[str]:
    """The plugin directories a task session installs: every installable one (the step proposers' strategy is no
    plugin of a session)."""
    return [rel for rel in plugin_dirs(root) if rel != PROPOSER_BUNDLE and installable(Path(root) / rel)]


def in_strategy(path: str) -> bool:
    return path == PROPOSER_BUNDLE or path.startswith(PROPOSER_BUNDLE + '/')


def hidden_from_tasks(path: str) -> bool:
    """Is a file of a checkpoint's tree none of what a task session sees: the step proposers' strategy, an
    evolution record."""
    return in_strategy(path) or bool(RECORD.match(path))


def hidden_from_step_proposer(path: str, run_id: str, steps: Iterable[str]) -> bool:
    """Is a file of a checkpoint's tree none of what a step proposer sees: the strategy it works by (it has it as
    its prompt, and it is not its to change), and the evolution records of everything but its own cycle's steps
    (`steps`: step-<j>, ... of the run `run_id`)."""
    if in_strategy(path):
        return True
    m = RECORD.match(path)
    return bool(m) and not any(m[2].startswith(f'{run_id}/{s}/') for s in steps)


SESSION_STATIC = 'ae-session'                       # the static plugin every session has
PROPOSER_STATIC = ('clinical-norms', 'deepseek-harness-docs')   # static plugins that are the proposer's alone: not
                                                               # installed for a task session, not in its view


def profile_plugins(role: str, plugins: Path, statics: Path) -> list[Path]:
    """The plugins of a role's dsh profile, as directories: static_ae-session first.
      task      every static plugin but the proposer's, and every plugin of the tree
      proposer  static_ae-session and the proposer's static plugins (its strategy comes to it as its prompt)
      outer     static_ae-session
    One list for the sessions the engine starts, for the gate, and for `ae-check --compose`."""
    plugins, statics = Path(plugins), Path(statics)
    names = sorted(d.name for d in statics.iterdir() if d.is_dir() and installable(d)) if statics.is_dir() else []
    names.sort(key=lambda n: (n != SESSION_STATIC, n))
    if role == 'proposer':
        return [statics / n for n in names if n == SESSION_STATIC or n in PROPOSER_STATIC]
    if role == 'outer':
        return [statics / n for n in names if n == SESSION_STATIC]
    if role != 'task':
        raise RuleError(f'{role!r} is no role ({", ".join(ROLES)})')
    return [statics / n for n in names if n not in PROPOSER_STATIC] + [plugins / rel for rel in task_plugins(plugins)]


# ---------------------------------------------------------------------- sizes
def parse_size(v: Any) -> float:
    """Bytes of 512m, 2g, 0.5g, 1024, 1.5GiB."""
    if isinstance(v, bool):
        raise ValueError(f'not a size: {v!r}')
    if isinstance(v, (int, float)):
        return float(v)
    m = SIZE.match(str(v).strip())
    if not m:
        raise ValueError(f'not a size: {v!r}')
    return float(m[1]) * {'': 1, 'k': 2**10, 'm': 2**20, 'g': 2**30, 't': 2**40}[m[2].lower()]


# ---------------------------------------------------------------------- services
def service_dirs(root: Path) -> list[str]:
    """The services of a plugin (or of a task): the directories of its back/."""
    back = Path(root) / 'back'
    return sorted(d.name for d in back.iterdir() if d.is_dir() and not d.name.startswith('.')) if back.is_dir() else []


def service_id(pid: str, service: str) -> str:
    return f'{pid}_{service}'


def read_service_yml(path: Path) -> dict:
    """A service.yml, checked: {cpus: float, mem_limit: bytes, mem_request: bytes, ports: [int], environment:
    {str: str}, shm_size: bytes | None}. Raises RuleError."""
    import yaml
    try:
        data = yaml.safe_load(Path(path).read_text())
    except FileNotFoundError:
        raise RuleError(f'{SERVICE_YML} is missing ({SERVICE_HINT})')
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        raise RuleError(f'{SERVICE_YML}: {e}')
    if not isinstance(data, dict):
        raise RuleError(f'{SERVICE_YML}: a mapping of {", ".join(SERVICE_REQUIRED)}')
    missing = [k for k in SERVICE_REQUIRED if k not in data]
    extra = sorted(set(data) - set(SERVICE_REQUIRED) - set(SERVICE_OPTIONAL))
    if missing or extra:
        raise RuleError(f'{SERVICE_YML}: ' + '; '.join(
            ([f'missing {", ".join(missing)} (measure what the service needs)'] if missing else [])
            + ([f'unknown keys {extra} (known: {", ".join(SERVICE_REQUIRED + SERVICE_OPTIONAL)})'] if extra else [])))
    res: dict[str, Any] = {}
    try:
        res['cpus'] = float(data['cpus'])
        if isinstance(data['cpus'], bool) or res['cpus'] <= 0:
            raise ValueError('cpus must be > 0')
        res['mem_limit'] = parse_size(data['mem_limit'])
        res['mem_request'] = parse_size(data['mem_request'])
        if res['mem_request'] > res['mem_limit']:
            raise ValueError('mem_request is more than mem_limit')
        ports = data['ports']
        if not isinstance(ports, list) or not all(isinstance(p, int) and not isinstance(p, bool) and 0 < p < 65536
                                                  for p in ports):
            raise ValueError('ports is a list of TCP port numbers ([] for none)')
        res['ports'] = sorted(set(ports))
        env = data.get('environment') or {}
        if not isinstance(env, dict) or not all(isinstance(k, str) and isinstance(v, (str, int, float))
                                                and not isinstance(v, bool) for k, v in env.items()):
            raise ValueError('environment is a mapping of names to strings')
        res['environment'] = {k: str(v) for k, v in env.items()}
        res['shm_size'] = parse_size(data['shm_size']) if data.get('shm_size') is not None else None
    except (ValueError, TypeError) as e:
        raise RuleError(f'{SERVICE_YML}: {e}')
    return res


def check_service(svc_dir: Path, has_blob: Callable[[str], bool] | None = None, blob_image: bool = True) -> list[str]:
    """Problems of one service directory. `blob_image`: its image must be a link to a blob (a plugin's service; a
    task's or a static plugin's is any file)."""
    svc_dir = Path(svc_dir)
    errs = []
    name = svc_dir.name
    if not KEBAB.match(name):
        errs.append(f'back/{name}: a service name is lowercase kebab-case')
    if not (svc_dir / 'build/Dockerfile').is_file():
        errs.append(f'back/{name}: no build/Dockerfile (the build context of its image)')
    tar = svc_dir / SERVICE_IMAGE
    if not tar.is_symlink() and not tar.exists():
        errs.append(f'back/{name}: no {SERVICE_IMAGE} (docker save <image> | zstd > {SERVICE_IMAGE}'
                    + (', then `ae-blob add` it)' if blob_image else ')'))
    elif blob_image:
        if not blob_of(tar):
            errs.append(f'back/{name}: {SERVICE_IMAGE} must be a blob link (`ae-blob add` it)')
        elif has_blob is not None and not has_blob(blob_of(tar)):
            errs.append(f'back/{name}: {SERVICE_IMAGE}: its blob {blob_of(tar)} is not in the store')
    if not (svc_dir / SERVICE_SCRIPT).is_file():
        errs.append(f'back/{name}: no {SERVICE_SCRIPT} (run as root in the service\'s container at every step: it starts '
                    'the service and exits 0 once it is ready)')
    try:
        read_service_yml(svc_dir / SERVICE_YML)
    except RuleError as e:
        errs.append(f'back/{name}: {e}')
    return errs


def service_map(root: Path) -> dict[str, dict]:
    """{service id: {rel, service, dir, blob}} of a plugins tree; blob: the name of its image's blob (None when its
    image is no blob link)."""
    res = {}
    for rel in plugin_dirs(root):
        for svc in service_dirs(Path(root) / rel):
            d = Path(root) / rel / 'back' / svc
            res[service_id(plugin_id(rel), svc)] = {'rel': rel, 'service': svc, 'dir': d,
                                                    'blob': blob_of(d / SERVICE_IMAGE)}
    return res


# ---------------------------------------------------------------------- blobs
def blob_ext(name: str) -> str:
    """The extension a file's blob keeps (.tar.zst, .csv): what programs recognize the file by."""
    m = re.search(r'((?:\.[A-Za-z0-9]{1,10}){1,3})$', name)
    ext = m.group(1) if m else ''
    return ext if len(ext) <= 20 and ext != DIR_BLOB_EXT else ''


def hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def hash_dir(path: Path) -> str:
    """A directory's content: the sha256 of its files' relative paths and hashes (and its symlinks' targets)."""
    path = Path(path)
    h = hashlib.sha256()
    for f in sorted(path.rglob('*'), key=lambda p: p.relative_to(path).as_posix()):
        rel = f.relative_to(path).as_posix().encode()
        if f.is_symlink():
            h.update(b'L ' + rel + b'\0' + os.readlink(f).encode() + b'\n')
        elif f.is_file():
            h.update(b'F ' + rel + b'\0' + hash_file(f).encode() + b'\n')
    return h.hexdigest()


def blob_name(path: Path) -> str:
    """The name a file or directory has as a blob."""
    path = Path(path)
    if path.is_dir() and not path.is_symlink():
        return hash_dir(path) + DIR_BLOB_EXT
    return hash_file(path) + blob_ext(path.name)


def blob_matches(path: Path, name: str) -> bool:
    """Whether a file or directory is the blob its name says."""
    path = Path(path)
    if name.endswith(DIR_BLOB_EXT):
        return path.is_dir() and not path.is_symlink() and name.startswith(hash_dir(path))
    return path.is_file() and not path.is_symlink() and name.startswith(hash_file(path))


def blob_of(path: Path) -> str | None:
    """The blob a symlink of a plugins tree points to (its name in the store), or None."""
    if not Path(path).is_symlink():
        return None
    target = PurePosixPath(os.readlink(path))
    if not target.is_absolute() and len(target.parts) >= 2 and target.parts[-2] == BLOBS and BLOB_NAME.match(target.name):
        return target.name
    return None


def blob_link(path: Path, root: Path, name: str) -> str:
    """The relative symlink target from `path` (in the tree at `root`) to the blob `name`."""
    return os.path.relpath(Path(root) / BLOBS / name, Path(path).parent)


def check_links(plugin_root: Path, root: Path, has_blob: Callable[[str], bool] | None = None) -> list[str]:
    """Every symlink of a plugin is a link to a blob of the store, from inside the tree."""
    errs = []
    for p in sorted(Path(plugin_root).rglob('*')):
        if not p.is_symlink():
            continue
        rel = p.relative_to(root)
        name = blob_of(p)
        if name is None:
            errs.append(f'{rel}: a symlink must point to a blob, ../(..)/{BLOBS}/<sha256><ext> (`ae-blob add`)')
        elif os.path.normpath(Path(p.parent, os.readlink(p))) != os.path.normpath(Path(root) / BLOBS / name):
            errs.append(f'{rel}: its link does not lead to the tree\'s {BLOBS}/ ({os.readlink(p)})')
        elif has_blob is not None and not has_blob(name):
            errs.append(f'{rel}: blob {name} is not in the store')
    return errs


def tree_blob_links(root: Path) -> set[str]:
    """The blobs the plugins of a tree link to."""
    res = set()
    for rel in plugin_dirs(root):
        for dirpath, dirnames, filenames in os.walk(Path(root) / rel):
            for n in dirnames + filenames:
                name = blob_of(Path(dirpath) / n)
                if name:
                    res.add(name)
    return res


# ---------------------------------------------------------------------- skills
def read_skill(path: Path) -> tuple[dict | None, str | None]:
    """A skill file as dsh's skill provider loads it: (its header, None), or (None, why no session would ever see
    it). dsh skips such a file with a warning in its log and nothing else."""
    import yaml
    try:
        raw = Path(path).read_text()
    except (OSError, UnicodeDecodeError) as e:
        return None, f'cannot be read as text ({type(e).__name__})'
    lines = raw.split('\n')
    if lines[0].rstrip('\r') != '---':
        return None, 'no YAML header: its first line must be `---`'
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip('\r') == '---'), None)
    if end is None:
        return None, 'its YAML header is not closed by a `---` line'
    try:
        data = yaml.safe_load('\n'.join(lines[1:end]))
    except yaml.YAMLError as e:
        mark = getattr(e, 'problem_mark', None)
        where = f' (line {mark.line + 2}, column {mark.column + 1})' if mark is not None else ''
        return None, (f'its YAML header does not parse{where}: {getattr(e, "problem", None) or e}; quote a value that '
                      'holds `: ` or ` #`')
    if not isinstance(data, dict):
        return None, 'its YAML header is not a mapping of name and description'
    for k in ('name', 'description'):
        if not isinstance(data.get(k), str) or not data[k].strip():
            return None, f'its header has no `{k}` (a non-empty string)'
    if not SKILL_NAME.match(data['name']):
        return None, f'its name {data["name"]!r} is not lowercase kebab-case'
    return data, None


def skill_files(plugin_root: Path) -> list[tuple[str, Path]]:
    """(the name its place gives it, the file) of every skill of a plugin: skills/<name>/SKILL.md."""
    d = Path(plugin_root) / 'skills'
    return [(e.name, e / 'SKILL.md') for e in (sorted(d.iterdir()) if d.is_dir() else [])
            if e.is_dir() and not e.name.startswith('.')]


def check_skills(plugin_root: Path) -> list[str]:
    errs = []
    for name, f in skill_files(plugin_root):
        if not f.is_file():
            errs.append(f'skills/{name}: no SKILL.md ({SKILL_HINT})')
            continue
        data, why = read_skill(f)
        if why:
            errs.append(f'skills/{name}/SKILL.md: no session would load this skill: {why} ({SKILL_HINT})')
        elif data['name'] != name:
            errs.append(f'skills/{name}/SKILL.md: its name is {data["name"]!r}, its directory says {name!r}')
    return errs


def skills_of(plugin_root: Path) -> dict[str, dict]:
    """{name: header} of the skills of a plugin that a session loads."""
    res = {}
    for _, f in skill_files(plugin_root):
        data, _why = read_skill(f) if f.is_file() else (None, 'missing')
        if data is not None:
            res[data['name']] = data
    return res


def check_skill_names(root: Path) -> list[str]:
    """A session has one skill of a name: two plugins of one profile with a skill of the same name hide one another.
    A task session's profile is every plugin but the proposer's bundle; that bundle is the proposer's."""
    errs = []
    seen: dict[str, str] = {}
    for rel in plugin_dirs(root):
        if rel == PROPOSER_BUNDLE:
            continue
        for name in skills_of(Path(root) / rel):
            first = seen.setdefault(name, rel)
            if first != rel:
                errs.append(f'{rel}: its skill `{name}` has the name of a skill of {first}: a session sees one of them')
    return errs


# ---------------------------------------------------------------------- the raw resources a plugin uses
def read_raw_decl(plugin_root: Path) -> list[dict]:
    """A plugin's raw_resources.yml, checked: [{id, mount, note}] ([] when it has none). Raises RuleError."""
    import yaml
    f = Path(plugin_root) / RAW_DECL
    try:
        data = yaml.safe_load(f.read_text())
    except FileNotFoundError:
        return []
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        raise RuleError(f'{RAW_DECL}: {e}')
    if data is None:
        return []
    if not isinstance(data, list) or not all(isinstance(e, dict) for e in data):
        raise RuleError(f'{RAW_DECL}: a list of entries')
    res, seen = [], set()
    for i, e in enumerate(data, 1):
        rid = e.get('id')
        if not isinstance(rid, str) or not KEBAB.match(rid):
            raise RuleError(f'{RAW_DECL}: entry {i}: `id` is the kebab-case id of a raw resource')
        if rid in seen:
            raise RuleError(f'{RAW_DECL}: two entries for {rid}')
        seen.add(rid)
        extra = sorted(set(e) - {'id', 'mount', 'note'})
        if extra:
            raise RuleError(f'{RAW_DECL}: {rid}: unknown keys {extra} (known: id, mount, note)')
        if not isinstance(e.get('mount', False), bool):
            raise RuleError(f'{RAW_DECL}: {rid}: `mount` is true or false')
        if e.get('note') is not None and not isinstance(e['note'], str):
            raise RuleError(f'{RAW_DECL}: {rid}: `note` is text')
        res.append({'id': rid, 'mount': bool(e.get('mount', False)), 'note': (e.get('note') or '').strip()})
    return res


def check_raw_decl(plugin_root: Path, known: Iterable[str] | None = None) -> list[str]:
    """Problems of a plugin's raw_resources.yml; `known`: the ids of the process's raw resources."""
    try:
        entries = read_raw_decl(plugin_root)
    except RuleError as e:
        return [f'{e} ({RAW_HINT})']
    if known is None:
        return []
    known = set(known)
    return [f'{RAW_DECL}: {e["id"]} is no raw resource of this process (see /raw_resources/index.json; ask for a new '
            'one with the request_raw_resource tool)' for e in entries if e['id'] not in known]


def mounted_raw(plugin_root: Path) -> list[str]:
    """The raw resources a plugin's services get mounted; [] when its declaration does not read."""
    try:
        return [e['id'] for e in read_raw_decl(plugin_root) if e['mount']]
    except RuleError:
        return []


# ---------------------------------------------------------------------- the process's raw resources (reading)
RAW_USABLE = '可用'
RAW_UNUSABLE = '不可用'
SECRET_MAX = 4096           # a file this small in a usable resource may be a key: no commit may hold its content
SECRET_MIN = 12


def raw_index(root: Path) -> list[dict]:
    """<raw_resources>/index.json: [{id, status, get_idx, note}]; a missing file is an empty index."""
    try:
        data = json.loads((Path(root) / 'index.json').read_text())
    except FileNotFoundError:
        return []
    if not isinstance(data, list) or not all(isinstance(e, dict) and isinstance(e.get('id'), str) for e in data):
        raise RuleError(f'{root}/index.json is not a list of {{id, status, get_idx, note}}')
    return data


def raw_files(root: Path, rid: str, entries: list[dict] | None = None) -> Path | None:
    """The files/ of a usable resource's current get; None when the resource is not usable."""
    for e in entries if entries is not None else raw_index(root):
        if e['id'] == rid:
            if e.get('status') != RAW_USABLE or not isinstance(e.get('get_idx'), int) or isinstance(e.get('get_idx'), bool):
                return None
            d = Path(root) / rid / f'get_{e["get_idx"]}' / 'files'
            return d if d.is_dir() else None
    return None


def raw_usable(root: Path) -> dict[str, Path]:
    """{id: files/} of every usable resource."""
    entries = raw_index(root)
    res = {}
    for e in entries:
        d = raw_files(root, e['id'], entries)
        if d is not None:
            res[e['id']] = d
    return res


def raw_secrets(root: Path) -> list[tuple[str, str]]:
    """(resource id, text) of what may be keys: the content of every small one-line file of a usable resource that
    the caller can read (documents apart). No commit may hold one of them."""
    res = []
    for rid, d in raw_usable(root).items():
        try:
            files = sorted(d.iterdir())
        except OSError:
            continue
        for f in files:
            try:
                if not f.is_file() or f.is_symlink() or f.suffix.lower() in ('.md', '.json', '.yml', '.yaml', '.txt') \
                        or f.stat().st_size > SECRET_MAX:
                    continue
                text = f.read_text().strip()
            except (OSError, UnicodeDecodeError):
                continue
            if len(text) >= SECRET_MIN and '\n' not in text:
                res.append((rid, text))
    return res


def secret_problems(added_text: str, secrets: list[tuple[str, str]]) -> list[str]:
    """A commit holds no key of a raw resource: `added_text` is what it adds."""
    return [f'what you add holds the content of a file of the raw resource `{rid}` (a key?): a plugin keeps no copy of a '
            f'raw resource\'s key; declare the resource in the plugin\'s {RAW_DECL} with mount: true and read '
            f'/raw_resources/{rid}/ in its service' for rid, text in secrets if text in added_text]


# ---------------------------------------------------------------------- a plugin, a tree
def check_plugin(plugin_root: Path, pid: str, has_blob: Callable[[str], bool] | None = None,
                 raw_ids: Iterable[str] | None = None) -> list[str]:
    """Problems of the plugin at plugin_root (its id pid); [] when it is fine."""
    import yaml
    root = Path(plugin_root)
    if is_tombstone(root):
        return []
    errs: list[str] = []
    if any((root / f).exists() for f in ('index.js', 'cordis.patch.yml', 'skills')) and not installable(root):
        errs.append('it has index.js, cordis.patch.yml or skills/ but no package.json: no session would install it')
    if installable(root):
        try:
            pkg = json.loads((root / 'package.json').read_text())
            if not isinstance(pkg, dict):
                raise ValueError('not a JSON object')
            if pkg.get('name') != pid:
                errs.append(f'package.json: "name" is {pkg.get("name")!r}, must be the plugin id {pid!r}')
            patch = ((pkg.get('dsh') or {}).get('bundle') or {}).get('patch')
            if not patch:
                errs.append('package.json: no "dsh": {"manifestVersion": 1, "bundle": {"patch": "./cordis.patch.yml"}}')
            elif not (root / patch).is_file():
                errs.append(f'package.json: the patch {patch} does not exist')
            else:
                rows = yaml.safe_load((root / patch).read_text())
                if rows is not None and not isinstance(rows, list):
                    errs.append(f'{patch}: must be a list of patch operations')
        except Exception as e:  # noqa: BLE001  (JSON or YAML syntax)
            errs.append(f'package.json: {e}')
    for svc in service_dirs(root):
        errs += check_service(root / 'back' / svc, has_blob)
    errs += check_skills(root)
    errs += check_raw_decl(root, raw_ids)
    return errs


def check_tree(root: Path, has_blob: Callable[[str], bool] | None = None,
               raw_ids: Iterable[str] | None = None) -> list[str]:
    """Problems of every plugin of a tree (each with its directory) and of the tree's layout."""
    root = Path(root)
    errs: list[str] = []
    raw_ids = None if raw_ids is None else set(raw_ids)
    for rel in plugin_dirs(root):
        if rel.startswith(BUNDLES_DIR + '/') and rel != PROPOSER_BUNDLE:
            errs.append(f'{rel}: `{BUNDLES_DIR}/` holds the step proposers\' strategy ({PROPOSER_BUNDLE}) and nothing else: a '
                        'plugin is a directory of the tree\'s root')
            continue
        name = PurePosixPath(rel).name
        if not KEBAB.match(name):
            errs.append(f'{rel}: a plugin name is lowercase kebab-case')
            continue
        errs += [f'{rel}: {e}' for e in check_plugin(root / rel, plugin_id(rel), has_blob, raw_ids)]
        errs += check_links(root / rel, root, has_blob)
    errs += check_skill_names(root)
    return errs


# ---------------------------------------------------------------------- evolution records
RECORD = re.compile(rf'^((?:{BUNDLES_DIR}/)?[^/]+)/{EVOLUTIONS}/(.+)$')


def records(listing: Iterable[tuple[str, str]]) -> dict[str, str]:
    """{path: content id} of the evolution records among the (path, content id) pairs of a tree."""
    res = {}
    for path, sha in listing:
        m = RECORD.match(path)
        if m and m[1] not in (BUNDLES_DIR, BLOBS):
            res[path] = sha
    return res


def check_records(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """The records only grow: every record of `before` is in `after`, unchanged. A plugin that is removed keeps its
    evolutions/ (a tombstone)."""
    errs = []
    for path, sha in sorted(before.items()):
        if path not in after:
            errs.append(f'{path} is gone: evolution records are never removed (a plugin you remove keeps its '
                        f'{EVOLUTIONS}/ and nothing else)')
        elif after[path] != sha:
            errs.append(f'{path} was edited: evolution records are never changed')
    return errs


def read_record(text: str) -> tuple[dict | None, str | None]:
    """An evolution record's header: (it, None) or (None, what is wrong)."""
    import yaml
    lines = text.split('\n')
    if lines[0].rstrip('\r') != '---':
        return None, 'no YAML header: its first line must be `---`'
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip('\r') == '---'), None)
    if end is None:
        return None, 'its YAML header is not closed by a `---` line'
    try:
        data = yaml.safe_load('\n'.join(lines[1:end]))
    except yaml.YAMLError as e:
        return None, f'its YAML header does not parse: {getattr(e, "problem", None) or e}'
    if not isinstance(data, dict):
        return None, 'its YAML header is not a mapping'
    missing = [k for k in RECORD_KEYS if k not in data]
    if missing:
        return None, f'its header lacks {", ".join(missing)}'
    if not isinstance(data['modified plugins'], list) or not all(isinstance(x, str) for x in data['modified plugins']):
        return None, '`modified plugins` is a list of plugin ids'
    if not str(data['proposer session id'] or '').strip():
        return None, '`proposer session id` is empty'
    body = '\n'.join(lines[end + 1:])
    for section in ('# global summary', '# local modifications'):
        if section not in body.lower():
            return None, f'it has no `{section}` section'
    return data, None


def changed_plugins(paths: Iterable[str]) -> tuple[list[str], list[str]]:
    """(the plugin directories a set of changed files touches other than by their evolution records, the changed
    files that belong to no plugin)."""
    plugins, outside = set(), []
    for path in paths:
        rel = plugin_of(path)
        if rel is None:
            outside.append(path)
        elif not RECORD.match(path):
            plugins.add(rel)
    return sorted(plugins), sorted(outside)


def check_step_records(changed: Iterable[str], added: dict[str, str], run_step: str, base: str,
                       name: str = RECORD_NAME) -> list[str]:
    """A commit's own records: every plugin it changes has the new record evolutions/<run>/<step>/proposer.md, whose
    header names every changed plugin and the commit it started from. `changed`: the files the commit changes;
    `added`: {path: text} of the records it adds; `run_step`: run-<i>/step-<j>. (The outer proposer's: `run_step`
    run-<i>/cycle-<k>, `name` outer.md.)"""
    plugins, outside = changed_plugins(changed)
    errs = [f'{p}: a file outside every plugin: only plugins are changed' for p in outside]
    ids = sorted(plugin_id(rel) for rel in plugins)
    for rel in plugins:
        path = f'{rel}/{EVOLUTIONS}/{run_step}/{name}'
        if path not in added:
            errs.append(f'{rel}: changed without its evolution record {path} ({RECORD_HINT})')
            continue
        data, why = read_record(added[path])
        if why:
            errs.append(f'{path}: {why} ({RECORD_HINT})')
            continue
        missing = [i for i in ids if i not in data['modified plugins']]
        if missing:
            errs.append(f'{path}: `modified plugins` lacks {", ".join(missing)}: it names every plugin this commit changes')
        if str(data['commit_before']).strip() != base:
            errs.append(f'{path}: `commit_before` is {str(data["commit_before"]).strip()[:12]!r}, the commit you started '
                        f'from is {base}')
    for path in sorted(added):
        m = RECORD.match(path)
        if m and m[2] != f'{run_step}/{name}':
            errs.append(f'{path}: this step\'s records are <plugin>/{EVOLUTIONS}/{run_step}/{name}')
    return errs


# ---------------------------------------------------------------------- who may change what
def check_strategy(root: Path) -> list[str]:
    """A checkpoint's tree has the step proposers' strategy: at least one prompt file."""
    d = Path(root) / STRATEGY_PROMPTS
    if not d.is_dir() or not any(f.is_file() and f.suffix == '.md' for f in d.iterdir()):
        return [f'{STRATEGY_PROMPTS}/: no prompt file (*.md): the step proposers would work by nothing']
    return []


def step_proposer_reach(changed: Iterable[str]) -> list[str]:
    """A step proposer changes plugins; `bundles/` is not its to change (the strategy it works by is set for it)."""
    mine = sorted(p for p in changed if p == BUNDLES_DIR or p.startswith(BUNDLES_DIR + '/'))
    return [f'{p}: `{BUNDLES_DIR}/` is not yours to change: your plugins are directories of the tree\'s root'
            for p in mine[:20]]


EVIDENCE = re.compile(r'\bstep-[1-9][0-9]*\b')


def check_outer_change(changed: Iterable[str], added: dict[str, str], run_cycle: str, base: str) -> list[str]:
    """The outer proposer's commit: it changes prompt files of the strategy and nothing else, and it has its record
    (bundles/evolve-proposer/evolutions/<run>/cycle-<k>/outer.md), in which every modification says which evolve
    steps it rests on. `changed`: the files the commit changes; `added`: {path: text} of the records it adds."""
    changed = sorted(changed)
    record = f'{PROPOSER_BUNDLE}/{EVOLUTIONS}/{run_cycle}/{OUTER_RECORD_NAME}'
    errs = [f'{p}: not yours to change: you change the prompt files of the strategy ({STRATEGY_PROMPTS}/*.md) and '
            'nothing else' for p in changed
            if p != record and not (p.startswith(STRATEGY_PROMPTS + '/') and p.endswith('.md') and p.count('/') == 3)]
    if not any(p.startswith(STRATEGY_PROMPTS + '/') for p in changed):
        return errs + (['your commit changes no prompt file of the strategy: a record without a change is no commit '
                        '(to leave the strategy as it is, do not commit)'] if not errs else [])
    errs += check_step_records([p for p in changed if in_strategy(p)], added, run_cycle, base, OUTER_RECORD_NAME)
    if record in added and not errs:
        body = added[record].split('\n---', 2)[-1]
        mods = re.split(r'(?m)^## modification\b.*$', body.split('# local modifications', 1)[-1])[1:]
        if not mods:
            errs.append(f'{record}: it describes no modification (`## modification <n>` under `# local modifications`)')
        for n, mod in enumerate(mods, 1):
            why = re.split(r'(?i)reasons\s*&\s*evidences\s*:', mod, 1)
            if len(why) < 2 or not EVIDENCE.search(why[1]):
                errs.append(f'{record}: modification {n} names no evolve step in its reasons & evidences: every '
                            'sentence you add to the strategy rests on what evolve steps show (say which: step-<j>, '
                            'and which sessions, commits or records of it)')
    return errs


# ---------------------------------------------------------------------- nothing of the validation leaves it
SHINGLE = 8                 # this many words in a row that a validation task has and no evolve task: a passage of it
TASK_TEXT = ('.md', '.txt', '.json', '.jsonl', '.yml', '.yaml', '.csv', '.tsv', '.py', '.sh', '')
TASK_TEXT_MAX = 1 << 20


def words(text: str) -> list[str]:
    return re.findall(r'[^\W_]+', text.lower())


def _strings(node: Any) -> Iterable[str]:
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield str(k)
            yield from _strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v)


def task_texts(task_root: Path) -> Iterable[str]:
    """The texts of a task: its files that are text and not large; of a JSON file its strings, each by itself."""
    for f in sorted(Path(task_root).rglob('*')):
        try:
            if not f.is_file() or f.is_symlink() or f.suffix.lower() not in TASK_TEXT or f.stat().st_size > TASK_TEXT_MAX:
                continue
            text = f.read_text()
        except (OSError, UnicodeDecodeError):
            continue
        if f.suffix.lower() == '.json':
            try:
                yield from _strings(json.loads(text))
                continue
            except ValueError:
                pass
        yield text


def shingles(texts: Iterable[str], n: int = SHINGLE) -> set[int]:
    res: set[int] = set()
    for text in texts:
        w = words(text)
        res.update(hash(tuple(w[i:i + n])) for i in range(len(w) - n + 1))
    return res


def task_dirs(root: Path) -> list[Path]:
    root = Path(root)
    return sorted(d for d in root.glob('*/*') if d.is_dir()) if root.is_dir() else []


def validation_marks(validate_root: Path, evolve_root: Path | None = None) -> dict:
    """What of the validate tasks must not be in what the outer proposer writes: {'shingles': the passages only they
    have (SHINGLE words in a row that no evolve task has), 'names': their ids and paths, 'kinds': the names of their
    kinds (the bench directories)}."""
    tasks = task_dirs(validate_root)
    own = shingles(t for d in tasks for t in task_texts(d))
    if own and evolve_root is not None:
        own -= shingles(t for d in task_dirs(evolve_root) for t in task_texts(d))
    taken = {d.name for d in task_dirs(evolve_root)} if evolve_root is not None else set()
    names: set[str] = set()
    for d in tasks:
        names |= {f'task_{d.parent.name}_{d.name}', f'{d.parent.name}/{d.name}'}
        if d.name not in taken:
            names.add(d.name)
    return {'shingles': own, 'names': sorted(names), 'kinds': sorted({d.parent.name for d in tasks})}


def _named(term: str, text: str) -> bool:
    return bool(re.search(r'(?<![A-Za-z0-9_-])' + re.escape(term) + r'(?![A-Za-z0-9_-])', text, re.I))


def validation_leaks(strategy: str, record: str, marks: dict, terms: Iterable[str] = ()) -> list[str]:
    """What the outer proposer added (`strategy`: to the prompt files; `record`: its record) holds nothing of a
    validation task: no passage of one, no name of one, not the source of one (`terms`: what names the tasks'
    sources, known to the engine alone); and the strategy names no kind of task."""
    errs = []
    for what, text in (('the strategy', strategy), ('your record', record)):
        w = words(text)
        hit = next((i for i in range(len(w) - SHINGLE + 1) if hash(tuple(w[i:i + SHINGLE])) in marks['shingles']), None)
        if hit is not None:
            errs.append(f'{what} repeats a passage of a validation task ("{" ".join(w[hit:hit + SHINGLE])} ..."): nothing '
                        'of a validation task goes into it')
        named = [n for n in marks['names'] if _named(n, text)]
        if named:
            errs.append(f'{what} names validation task(s): {", ".join(named[:8])}: nothing of a validation task goes into it')
        sources = sorted({t for t in terms if t.strip() and t.strip().lower() in text.lower()})
        if sources:
            errs.append(f'{what} names where tasks come from ({", ".join(sources[:8])}): leave that out')
    kinds = [k for k in marks['kinds'] if _named(k, strategy)]
    if kinds:
        errs.append(f'the strategy names kind(s) of task ({", ".join(kinds)}): what it says is about how the step '
                    'proposers work, for every kind of task; they learn what tasks there are from their own batch')
    return errs
