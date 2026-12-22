"""A task's two configuration files.

task.engine.yml: what the engine sets up for the task's session (missing file or key: the default).

    profile: headless                 # headless | web (a person does the task in the browser)
    allow: [curl, git]                # the gated programs the session may use (runtime/gates); default none
    native_tools: [shell, files]      # the dsh native tool groups it has; default: every group, but goal and
                                      # workflow in a headless session (they are for a session with a person in it)
    verify_raw_resources: [umls-key]  # raw resources the task's verify_last reads: each is mounted read-only into
                                      # verify_last's box at /raw_resources/<id>/, the files of its current get, as
                                      # into a plugin's service; never into the session's box or the task's own
                                      # services. A run starts only when all of them are usable. Default none
    judge: openai/gpt-5.4,low         # the model the task's verify_last asks: <provider>/<model>[,<effort>], served by
                                      # an endpoint of models.yml (ae/models.py). verify_last gets it in its
                                      # environment: AE_JUDGE_PROVIDER, AE_JUDGE_BASE_URL (empty: the provider's own
                                      # endpoint), AE_JUDGE_API_KEY, AE_JUDGE_MODEL, AE_JUDGE_EFFORT (empty: the
                                      # model's default); never the session. A run starts only when an endpoint
                                      # serves it. Default none

task.patch.yml: the plugins' settings for this task's session, by the id of the row a plugin inserts.

    static_ae-session:                   # the engine's own row: task.headless (maxSteps) and task.mcp (the MCP
      task: {headless: {maxSteps: 120}}   # server of one of the task's own services)
    pubmed:                           # any plugin's row: merged over the plugin's defaults (its cordis.patch.yml)
      maxResults: 5
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from . import models
from .util import KEBAB, RUNTIME, AeError

GATES_FILE = RUNTIME / 'gates'
PROFILES = ('headless', 'web')
SESSION_ROW = 'static_ae-session'      # (dsh has a row `session` of its own)

# dsh's model-facing native tools in groups: group -> the profile rows that register them. A group a task leaves out
# is switched off by disabling its rows; only tool rows, never the services they use. `skill` stays always.
NATIVE_TOOL_GROUPS: dict[str, list[str]] = {
    'shell': ['tool-bash', 'tool-jobs'],
    'files': ['tool-fs'],
    'file-search': ['tool-fs-search'],
    'web': ['tool-web'],
    'subagents': ['tool-subagent', 'tool-subagent-fork', 'tool-subagent-control', 'tool-subagent-list-agents'],
    'workflow': ['tool-workflow'],
    'todo': ['tool-todo'],
    'goal': ['tool-goal'],
    'plan': ['plan-mode'],
    'working-directory': ['tool-working-directory'],
    'mcp-resources': ['mcp-resources'],
}
HUMAN_ONLY = ('goal', 'workflow')       # their prompts speak of a person in the session
# the names of dsh's native tools: what a session is offered beyond these comes from plugins
NATIVE_TOOL_NAMES = frozenset({
    'bash', 'job_kill', 'job_list', 'job_output', 'read', 'write', 'edit', 'read_image', 'glob', 'grep', 'web_search',
    'web_fetch', 'subagent', 'subagent_fork', 'list_subagent_models', 'send_message', 'interrupt_agent', 'list_agents',
    'workflow', 'todo_write', 'create_goal', 'get_goal', 'update_goal', 'exit_plan_mode', 'working_directory',
    'list_mcp_resource_templates', 'list_mcp_resources', 'read_mcp_resource', 'skill', 'pwsh', 'ask_user_question'})


def gates() -> dict[str, list[str]]:
    """name -> the host paths of every gated program."""
    res = {}
    for line in GATES_FILE.read_text().splitlines():
        parts = line.split()
        if parts and not parts[0].startswith('#'):
            res[parts[0]] = parts[1:]
    return res


def masks(allow: list[str]) -> list[str]:
    """The paths masked in the view of a session whose task allows `allow`."""
    return [p for name, paths in gates().items() if name not in allow for p in paths if Path(p).exists()]


def default_native_tools(profile: str) -> list[str]:
    return [g for g in NATIVE_TOOL_GROUPS if not (profile == 'headless' and g in HUMAN_ONLY)]


ENGINE_KEYS = ('profile', 'allow', 'native_tools', 'verify_raw_resources', 'judge')


def parse_engine(text: str | None, where: str) -> dict:
    """The checked settings of a task.engine.yml's text (None: no file): {profile, allow, native_tools,
    verify_raw_resources, judge}."""
    try:
        data = yaml.safe_load(text or '') or {}
    except yaml.YAMLError as e:
        raise AeError(f'{where}: {e}')
    if not isinstance(data, dict):
        raise AeError(f'{where}: a mapping of {", ".join(ENGINE_KEYS)}')
    extra = sorted(set(data) - set(ENGINE_KEYS))
    if extra:
        raise AeError(f'{where}: unknown key(s) {extra} (known: {", ".join(ENGINE_KEYS)})')
    profile = data.get('profile', 'headless')
    if profile not in PROFILES:
        raise AeError(f'{where}: profile is headless or web, not {profile!r}')
    res = {'profile': profile}
    for key, known in (('allow', gates()), ('native_tools', NATIVE_TOOL_GROUPS)):
        value = data.get(key)
        if value is None:
            res[key] = [] if key == 'allow' else default_native_tools(profile)
            continue
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise AeError(f'{where}: {key} is a list of names')
        unknown = sorted(set(value) - set(known))
        if unknown:
            raise AeError(f'{where}: {key}: unknown {unknown} (known: {", ".join(known)})')
        res[key] = [x for x in known if x in value]
    raw = data.get('verify_raw_resources')
    if raw is None:
        raw = []
    if not isinstance(raw, list) or not all(isinstance(x, str) and KEBAB.match(x) for x in raw):
        raise AeError(f'{where}: verify_raw_resources is a list of raw resource ids (lowercase kebab-case)')
    res['verify_raw_resources'] = list(dict.fromkeys(raw))
    judge = data.get('judge')
    if judge is not None and not isinstance(judge, str):
        raise AeError(f'{where}: judge is a model, <provider>/<model>[,<effort>]')
    try:
        res['judge'] = models.parse(judge).spec if judge and judge.strip() else None
    except AeError as e:
        raise AeError(f'{where}: judge: {e}')
    return res


def read_engine(task_root: Path) -> dict:
    f = Path(task_root) / 'task.engine.yml'
    return parse_engine(f.read_text() if f.exists() else None, str(f))


def native_tool_rows(groups: list[str]) -> list[dict]:
    """Patch rows that switch off every native tool group not in `groups`."""
    return [{'id': r, 'disabled': True} for g, rows in NATIVE_TOOL_GROUPS.items() if g not in groups for r in rows]


# ---------------------------------------------------------------------- task.patch.yml
def deep_merge(base: dict, over: dict | None) -> dict:
    res = dict(base)
    for k, v in (over or {}).items():
        res[k] = deep_merge(res[k], v) if isinstance(v, dict) and isinstance(res.get(k), dict) else v
    return res


def plugin_rows(roots: list[Path]) -> dict[str, dict]:
    """{row id: its default config} of the rows the given plugins insert (their cordis.patch.yml)."""
    res: dict[str, dict] = {}
    for root in roots:
        f = Path(root) / 'cordis.patch.yml'
        try:
            ops = yaml.safe_load(f.read_text()) if f.exists() else []
        except (OSError, yaml.YAMLError):
            continue
        for op in ops if isinstance(ops, list) else []:
            for row in (op.get('insert') or []) if isinstance(op, dict) else []:
                if isinstance(row, dict) and row.get('id'):
                    res[row['id']] = row.get('config') or {}
    return res


def check_overrides(defaults: Any, over: Any, where: str) -> list[str]:
    """Overrides name settings the plugin has, with values of the default's kind: a plugin's schema ignores what it
    does not know, so a misspelt setting would silently do nothing. Returns the problems."""
    if isinstance(defaults, dict):
        if not isinstance(over, dict):
            return [f'{where}: expected a mapping, got {over!r}']
        if not defaults:                    # a free-form setting
            return []
        res = []
        for k, v in over.items():
            if k not in defaults:
                res.append(f'{where}.{k}: unknown setting (known: {", ".join(sorted(defaults))})')
            else:
                res += check_overrides(defaults[k], v, f'{where}.{k}')
        return res
    if isinstance(defaults, list):
        return [] if isinstance(over, list) else [f'{where}: expected a list, got {over!r}']
    kinds = {bool: (bool,), int: (int,), float: (int, float), str: (str,)}.get(type(defaults))
    if kinds and (not isinstance(over, kinds) or (isinstance(over, bool) and bool not in kinds)):
        return [f'{where}: expected {type(defaults).__name__}, got {over!r}']
    return []


# what a task may set in static_ae-session's row; everything else there is the engine's (role, facts, task.profile)
SESSION_TASK_KEYS = ('headless', 'mcp')


def read_patch(task_root: Path, rows: dict[str, dict]) -> tuple[dict[str, dict], list[str]]:
    """A task's task.patch.yml against the rows of the plugins its session installs: ({row id: its whole config for
    this task}, warnings). static_ae-session's row is checked strictly (it is the engine's); another plugin's settings
    go over its defaults, and a row no installed plugin has, or a setting it lacks, is a warning: plugins evolve, a
    task does not."""
    f = Path(task_root) / 'task.patch.yml'
    try:
        data = yaml.safe_load(f.read_text()) or {}
    except FileNotFoundError:
        return {}, []
    except yaml.YAMLError as e:
        raise AeError(f'{f}: {e}')
    if not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
        raise AeError(f'{f}: a mapping of row ids to their settings')
    configs, warnings = {}, []
    for rid, over in data.items():
        if rid == SESSION_ROW:
            task = over.get('task')
            if set(over) - {'task'} or not isinstance(task, dict) or set(task) - set(SESSION_TASK_KEYS):
                raise AeError(f'{f}: {SESSION_ROW} takes task.headless and task.mcp here (the profile is '
                              'task.engine.yml\'s; the rest is written by the engine)')
            problems = check_overrides((rows.get(SESSION_ROW) or {}).get('task') or {}, task, f'{SESSION_ROW}.task')
            if problems:
                raise AeError(f'{f}: ' + '; '.join(problems))
            configs[rid] = {'task': task}       # (the engine merges it into the row it writes)
            continue
        if rid not in rows:
            warnings.append(f'task.patch.yml: no plugin of this session has the row {rid!r}: its settings are not used')
            continue
        warnings += [f'task.patch.yml: {w}' for w in check_overrides(rows[rid], over, rid)]
        configs[rid] = deep_merge(rows[rid], over)
    return configs, warnings
