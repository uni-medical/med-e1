"""The sessions' models, and the judges of the tasks' verifications.

configs.json names a role's model as `<provider>/<model>[,<effort>]` (deepseek/qwen3.8-27b,low), and a task whose
verification asks a model names its judge the same way (task.engine.yml: judge). Where a model is served, and the key
for it, is in one file of the host, outside every process and every session's view:

    <AE_ROOT>/models.yml                  600, its owner's alone (AE_MODELS names another file)

    endpoints:
      - id: qwen                          a name for it
        provider: deepseek                the <provider> of the specs it serves
        base_url: http://.../anthropic    absent: the provider's own endpoint
        api: openai-completions           the protocol it speaks, where dsh has to be told: a provider that is not
                                          deepseek and not of dsh's pi-ai catalog (maas, a relay) must say it
                                          (openai-completions, openai-responses, anthropic-messages); never deepseek's
        models:                           the models it serves, as dsh declares a model (absent or empty: every
          - id: qwen3.8-27b               model of the provider)
            contextWindow: 262144
        key_env: AE_QWEN_API_KEY          the variable a session gets the key in (default below)
        api_key: sk-...                   the key

A judge may be served under another name than the one the tasks ask for (a task's files, and so its hash, name the
judge; an endpoint that has no model of that name can still serve it):

          - id: gpt-5.5                   what task.engine.yml names (openai/gpt-5.5,medium)
            served_as: deepseek-flash     what the endpoint is asked for
            efforts: {medium: high}       an effort the tasks name -> the one the endpoint is asked with

Both are of judges alone: a session's model is the one configs.json names (resolve refuses the two fields there).
A validation result belongs to who judged it as well as to what the session saw (judges_key; ae/run.py).

A model endpoint is not a raw resource: no proposer sees which endpoints there are, and no plugin can mount one.
A session's process gets the key of its own model in its environment, and no other (a task session: exactly that
one). The proposer also gets DEEPSEEK_API_KEY when the file has DeepSeek's own endpoint: dsh's web_search runs on it.
A task's verify_last gets its judge in its environment (judge_env); it runs after the session, in a box of root's.
"""
from __future__ import annotations

import os
import re
import stat
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .util import AE_ROOT, AeError

# configs.json's provider names -> dsh's
DSH_PROVIDER = {'deepseek': 'deepseek-official'}
PI_AI = ('anthropic', 'openai', 'google', 'openrouter', 'xai', 'groq', 'mistral')     # served by dsh's pi-ai adapter
ENDPOINT_KEYS = ('id', 'provider', 'base_url', 'api', 'models', 'key_env', 'api_key')
JUDGE_ENV = ('AE_JUDGE_PROVIDER', 'AE_JUDGE_BASE_URL', 'AE_JUDGE_API_KEY', 'AE_JUDGE_MODEL', 'AE_JUDGE_EFFORT')


@dataclass(frozen=True)
class Model:
    provider: str                   # as configs.json names it
    name: str
    effort: str | None = None
    base_url: str | None = None
    key_env: str = ''
    key: str = field(default='', repr=False)
    info: dict | None = None        # the model's declaration at its endpoint
    endpoint: str = ''              # the endpoint of models.yml that serves it (its id)
    served: str = ''                # a judge's: the name its endpoint is asked for (empty: `name`)
    served_effort: str | None = None    # a judge's: the effort its endpoint is asked with (None: `effort`)
    api: str | None = None          # the protocol its endpoint speaks, where models.yml says one (dsh's llm-pi-ai: api)

    @property
    def dsh_provider(self) -> str:
        return DSH_PROVIDER.get(self.provider, self.provider)

    @property
    def spec(self) -> str:
        return f'{self.provider}/{self.name}' + (f',{self.effort}' if self.effort else '')

    @property
    def asked(self) -> tuple[str, str]:
        """(model, effort) as the endpoint is asked: a judge's `served_as` and `efforts`, else what the spec says."""
        return self.served or self.name, (self.effort if self.served_effort is None else self.served_effort) or ''


def parse(spec: str) -> Model:
    """'<provider>/<model>[,<effort>]'."""
    head, _, effort = (spec or '').partition(',')
    provider, sep, name = head.partition('/')
    if not sep or not provider.strip() or not name.strip():
        raise AeError(f'model spec {spec!r} is not <provider>/<model>[,<effort>]')
    return Model(provider.strip(), name.strip(), effort.strip() or None)


def models_file() -> Path:
    return Path(os.environ.get('AE_MODELS') or AE_ROOT / 'models.yml')


def default_key_env(provider: str, eid: str, base_url: str | None) -> str:
    if base_url:
        return 'AE_' + re.sub(r'[^A-Z0-9]+', '_', eid.upper()).strip('_') + '_API_KEY'
    return re.sub(r'[^A-Z0-9]+', '_', provider.upper()).strip('_') + '_API_KEY'


def endpoints() -> list[dict]:
    """The model endpoints of models.yml: {id, provider, base_url, api, models, key_env, key}. No file: none."""
    f = models_file()
    try:
        st = f.stat()
    except FileNotFoundError:
        return []
    except OSError as err:
        raise AeError(f'{f}: {err}')
    if stat.S_IMODE(st.st_mode) & 0o077:
        raise AeError(f'{f} holds keys and others than its owner can read it: chmod 600 {f}')
    try:
        data = yaml.safe_load(f.read_text()) or {}
    except (OSError, yaml.YAMLError) as err:
        raise AeError(f'{f}: {err}')
    items = data.get('endpoints') if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise AeError(f'{f}: a mapping with `endpoints`, a list of {{{", ".join(ENDPOINT_KEYS)}}}')
    res, seen = [], set()
    for n, e in enumerate(items, 1):
        where = f'{f}: endpoint {n}'
        if not isinstance(e, dict) or set(e) - set(ENDPOINT_KEYS):
            raise AeError(f'{where}: a mapping of {", ".join(ENDPOINT_KEYS)}')
        eid, provider = str(e.get('id') or '').strip(), str(e.get('provider') or '').strip()
        if not eid or not provider or eid in seen:
            raise AeError(f'{where}: it needs an `id` of its own and a `provider`')
        seen.add(eid)
        models = e.get('models') or []
        if not isinstance(models, list) or not all(isinstance(m, dict) and isinstance(m.get('id'), str) for m in models):
            raise AeError(f'{where} ({eid}): `models` is a list of {{id: ...}} declarations')
        for m in models:
            served, efforts = m.get('served_as'), m.get('efforts')
            if served is not None and (not isinstance(served, str) or not served.strip()):
                raise AeError(f'{where} ({eid}): {m["id"]}: `served_as` is the name the endpoint is asked for')
            if efforts is not None and (not isinstance(efforts, dict) or not efforts or not all(
                    isinstance(k, str) and isinstance(v, str) and k.strip() and v.strip() for k, v in efforts.items())):
                raise AeError(f'{where} ({eid}): {m["id"]}: `efforts` maps an effort the tasks name to the one the '
                              'endpoint is asked with, e.g. {medium: high}')
        key = e.get('api_key')
        if not isinstance(key, str) or not key.strip() or '\n' in key.strip():
            raise AeError(f'{where} ({eid}): `api_key` is the key, one line')
        base = str(e.get('base_url') or '').strip() or None
        api = e.get('api')
        if api is not None and (not isinstance(api, str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]*', api.strip())):
            raise AeError(f'{where} ({eid}): `api` is the protocol the endpoint speaks, as dsh names it '
                          '(openai-completions, openai-responses, anthropic-messages)')
        if api is not None and provider == 'deepseek':
            raise AeError(f'{where} ({eid}): `api` is not of a deepseek endpoint (dsh\'s DeepSeek adapter speaks its own '
                          'protocol); it is for a provider served by dsh\'s pi-ai adapter')
        res.append({'id': eid, 'provider': provider, 'base_url': base, 'api': api.strip() if api else None, 'models': models,
                    'key_env': str(e.get('key_env') or '').strip() or default_key_env(provider, eid, base),
                    'key': key.strip()})
    return res


ALIAS_KEYS = ('served_as', 'efforts')        # of a judge's declaration: not dsh's, never in a session's profile


def resolve(spec: str, judge: bool = False) -> Model:
    """The model of a spec with the endpoint that serves it: the endpoint of its provider that lists the model, else
    one of its provider that lists none. A judge's declaration may say another name and other efforts to ask the
    endpoint with (served_as, efforts); a session's model may not: its declaration is dsh's."""
    m = parse(spec)
    every = endpoints()
    mine = [e for e in every if e['provider'] == m.provider]
    listed = [e for e in mine if any(x['id'] == m.name for x in e['models'])]
    chosen = (listed or [e for e in mine if not e['models']] or [None])[0]
    if chosen is None:
        have = ', '.join(f'{e["id"]} ({e["provider"]}: {", ".join(x["id"] for x in e["models"]) or "any model"})'
                         for e in every) or 'none'
        raise AeError(f'no model endpoint serves {m.provider}/{m.name}: {models_file()} needs an endpoint with '
                      f'`provider: {m.provider}` that lists the model (or lists none), with its `api_key`. '
                      f'Endpoints it has: {have}')
    info = next((x for x in chosen['models'] if x['id'] == m.name), None)
    alias = {k: info[k] for k in ALIAS_KEYS if info and k in info}
    if alias and not judge:
        raise AeError(f'{m.provider}/{m.name} is served under another name ({", ".join(alias)} in the endpoint '
                      f'{chosen["id"]} of {models_file()}): that is for a task\'s judge, not for a session\'s model')
    if info and alias:
        info = {k: v for k, v in info.items() if k not in ALIAS_KEYS}
    served = str(alias.get('served_as') or '').strip()
    efforts = {str(k).strip(): str(v).strip() for k, v in (alias.get('efforts') or {}).items()}
    return Model(m.provider, m.name, m.effort, chosen['base_url'], chosen['key_env'], chosen['key'], info, chosen['id'],
                 served=served, served_effort=efforts.get(m.effort or '') if efforts else None, api=chosen['api'])


def web_search_env() -> dict[str, str]:
    """{DEEPSEEK_API_KEY: key} when models.yml has DeepSeek's own endpoint (dsh's web_search runs on it)."""
    for e in endpoints():
        if e['provider'] == 'deepseek' and not e['base_url']:
            return {'DEEPSEEK_API_KEY': e['key']}
    return {}


def judge_env(spec: str) -> dict[str, str]:
    """What a task's verify_last is given of its judge (task.engine.yml: judge), in its environment: the provider,
    the endpoint's address (empty: the provider's own), the key, the model's name and the effort (empty: the
    model's default)."""
    m = resolve(spec, judge=True)
    model, effort = m.asked
    return dict(zip(JUDGE_ENV, (m.provider, m.base_url or '', m.key, model, effort)))


def judges_key(specs) -> str:
    """What tells a set of judges from the judges the tasks name: '' when every one of them is asked for by the name
    and the effort of its spec; else a short name of who is asked instead. A validation result is kept under a
    checkpoint's task tree with this at its end (ae/run.py): results that other judges gave are not this judge's."""
    asked = {}
    for spec in sorted({s for s in specs if s}):
        m = resolve(spec, judge=True)
        model, effort = m.asked
        if (model, effort) != (m.name, m.effort or ''):
            asked[m.spec] = f'{model},{effort}' if effort else model
    if not asked:
        return ''
    import hashlib
    return '+j' + hashlib.sha256('\n'.join(f'{k}={v}' for k, v in sorted(asked.items())).encode()).hexdigest()[:10]


def secrets() -> list[tuple[str, str]]:
    """[(what it is, the key)] of every endpoint: no commit of a proposer may hold one (ae/gate.py)."""
    return [(f'the key of the model endpoint {e["id"]}', e['key']) for e in endpoints()]
