"""The dsh patch overlay the engine writes for a session (task.runtime.patch.yml, proposer.runtime.patch.yml).

Every session, whatever its role: its model at the endpoint that serves it, with a retry policy that outlasts a
provider's bad minutes; full access and no approval (its user and its view are the isolation, not dsh's sandbox); no
session-log upload, no telemetry, no plugin manager. Then the native tool groups the session does not have, the
row of static_ae-session with what the engine knows of the step, and the settings of other plugins' rows.

A patch entry replaces a row's whole config, so every config written here is complete.
"""
from __future__ import annotations

from pathlib import Path

import yaml

from .models import PI_AI, Model
from .taskconf import SESSION_ROW, deep_merge, native_tool_rows, plugin_rows
from .util import AeError

# a provider that fails is tried again this often before the session's turn ends on the failure (dsh's default: 5)
RETRY = {'mode': 'normal', 'maxRetries': 10}
ALWAYS_OFF = ('session-log-deepseek', 'session-telemetry-otel', 'plugin-manager', 'tool-pwsh')
# dsh's native tool groups a proposer session does not have: those whose prompts speak of a person in the session
# (a proposer may start sessions of its own: subagents). The outer proposer has no web tool either: what it reads of
# the validation does not leave through a search
PROPOSER_NATIVE_OFF = ('workflow', 'goal')
OUTER_NATIVE_OFF = ('workflow', 'goal', 'web')
PERSONA_ROW = 'system-prompt'           # dsh's row whose personaPrefix a session's system prompt opens with


def model_rows(model: Model) -> list[dict]:
    rows: list[dict] = [{'id': 'agent-default-model', 'config': {
        'provider': model.dsh_provider, 'model': model.name, **({'reasoningEffort': model.effort} if model.effort else {})}}]
    if model.provider == 'deepseek':
        cfg: dict = {'apiKeyEnv': model.key_env, 'retryPolicy': RETRY}
        if model.base_url:
            cfg['baseURL'] = model.base_url
            cfg['models'] = [model.info or {'id': model.name, 'name': model.name}]
        rows.append({'id': 'llm-deepseek', 'config': cfg})
    else:
        if model.provider not in PI_AI and not (model.base_url and model.api):
            raise AeError(f'model provider {model.provider!r}: the engine knows deepseek and dsh\'s pi-ai providers '
                          f'({", ".join(PI_AI)}); another one needs, in its endpoint of models.yml, a `base_url` and '
                          'the protocol it speaks (`api`: openai-completions, openai-responses or anthropic-messages)')
        prof: dict = {'apiKeyEnv': model.key_env, 'retryPolicy': RETRY}
        if model.api:
            prof['api'] = model.api
        if model.base_url:
            prof['baseURL'] = model.base_url
        if model.info:
            prof['models'] = [model.info]
        rows.append({'id': 'llm-pi-ai', 'config': {'providers': {model.provider: prof}}})
    return rows


def fixed_rows(workspace: str) -> list[dict]:
    return [{'id': 'sandbox-policy', 'config': {'mode': 'danger-full-access', 'workspaceRoot': workspace}},
            {'id': 'approval', 'config': {'policy': 'never'}},
            {'id': 'hmr', 'disabled': True, 'config': {'root': []}},
            *({'id': r, 'disabled': True} for r in ALWAYS_OFF)]


def session_defaults(session_plugin: Path) -> dict:
    """static_ae-session's whole configuration with its defaults: its own cordis.patch.yml."""
    rows = plugin_rows([session_plugin])
    if SESSION_ROW not in rows:
        raise AeError(f'{session_plugin}/cordis.patch.yml inserts no row `{SESSION_ROW}`')
    return rows[SESSION_ROW]


def patch(*, model: Model, workspace: str, native_tools: list[str], session: dict,
          rows: dict[str, dict] | None = None, persona: str | None = None) -> str:
    """A session's patch file. `session`: the whole config of static_ae-session's row; `rows`: {row id: whole config}
    of other plugins' rows; `persona`: the line the role's system prompt opens with (static_ae-session's
    <role>/persona.txt)."""
    out = model_rows(model) + fixed_rows(workspace) + native_tool_rows(native_tools)
    if persona:
        out.append({'id': PERSONA_ROW, 'config': {'personaPrefix': persona}})
    out.append({'id': SESSION_ROW, 'config': session})
    out += [{'id': rid, 'config': cfg} for rid, cfg in sorted((rows or {}).items())]
    return '# written by the auto-evolving engine for this session\n' + yaml.safe_dump(out, sort_keys=False, width=200,
                                                                                       allow_unicode=True)


def session_config(defaults: dict, role: str, facts: dict, over: dict | None = None, profile: str = 'headless') -> dict:
    """The whole config of static_ae-session's row: the plugin's defaults, a task's overrides (task.patch.yml), and
    what only the engine writes: the role, the task's profile, the facts of the step."""
    cfg = deep_merge(defaults, over)
    cfg['role'] = role
    cfg['facts'] = facts
    cfg.setdefault('task', {})['profile'] = profile if role == 'task' else 'headless'
    return cfg
