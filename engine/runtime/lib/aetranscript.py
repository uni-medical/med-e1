"""dsh session logs (a dsh home's sessions/**/session.v4.jsonl.zstd): as events, as the facts the engine's digest
counts, and as text a reader can follow. Used by the engine on the host (ae/digest.py) and by `ae-transcript` in a
box. Standard library only.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

MAX_RESULT = 4000        # characters of a tool result in the rendered text
MAX_SYSTEM = 60000       # of a system prompt
# What a model request failed with when the failure is the provider's or the connection's (dsh's codes: providerError
# in dsh-llm-deepseek, classifyPiAiError in dsh-llm-pi-ai; any other HTTP status is HTTP_<status>). A session that ends
# on one of them did not fail its task. Not among them: CONTEXT_WINDOW_EXCEEDED and INVALID_REQUEST (what the session
# itself sent), ABORTED.
INFRA_CODES = {'AUTH', 'QUOTA', 'ACCOUNT_QUOTA', 'RATE_LIMIT', 'SERVER', 'TIMEOUT', 'TRANSPORT', 'EMPTY_RESPONSE',
               'STREAM_CLOSED', 'MALFORMED_RESPONSE', 'INVALID_RESPONSE', 'PI_AI_ERROR', 'UNKNOWN_MODEL',
               'MODEL_UNSUPPORTED', 'NO_ADAPTER', 'CLIENT_UPGRADE_REQUIRED'}


def infra_code(code: object) -> bool:
    return isinstance(code, str) and (code in INFRA_CODES or code.startswith('HTTP_'))


def events(path: Path | str) -> list[dict]:
    """A session log's events. The log of a session that still runs may end in a line being written: what precedes
    it is read."""
    path = Path(path)
    if path.suffix == '.zstd':
        with open(path, 'rb') as f:                  # through stdin: zstd refuses to read a symlink
            p = subprocess.run(['zstd', '-dcq'], stdin=f, capture_output=True)
        if p.returncode != 0 and not p.stdout:
            raise RuntimeError(f'zstd: {p.stderr.decode(errors="replace").strip()[-300:]}')
        raw = p.stdout.decode(errors='replace')
    else:
        raw = path.read_text(errors='replace')
    lines = [line for line in raw.split('\n') if line.strip()]       # not splitlines(): U+2028 inside JSON strings
    res = []
    for i, line in enumerate(lines):
        try:
            res.append(json.loads(line))
        except json.JSONDecodeError:
            if i < len(lines) - 1:
                raise
    return res


def session_logs(dsh_home: Path | str) -> list[Path]:
    """The session logs of a dsh home, oldest first."""
    root = Path(dsh_home) / 'sessions'
    logs = list(root.glob('**/session.v4.jsonl*')) if root.is_dir() else []
    return sorted(logs, key=lambda f: (f.stat().st_mtime, str(f)))


def sessions(dsh_home: Path | str) -> list[dict]:
    """[{id, log, events, subagent}] of a dsh home's sessions, oldest first; one that does not read is left out."""
    res = []
    for f in session_logs(dsh_home):
        try:
            evs = events(f)
        except Exception:  # noqa: BLE001  (a log that is corrupt)
            continue
        head = evs[0] if evs and evs[0].get('type') == 'session' else {}
        res.append({'id': f.parent.name, 'log': f, 'events': evs,
                    'subagent': bool(head.get('parentSession')) or head.get('origin') == 'subagent'})
    return res


def main_session(dsh_home: Path | str) -> dict | None:
    """The session a dsh home was made for: its first one that is no subagent's."""
    for s in sessions(dsh_home):
        if not s['subagent']:
            return s
    return None


def _text(content) -> str:
    if isinstance(content, str):
        return content
    parts = []
    for c in content or []:
        if not isinstance(c, dict):
            continue
        t = c.get('type')
        if t == 'text':
            parts.append(c.get('text', ''))
        elif t in ('reasoning', 'thinking'):
            parts.append('> (reasoning) ' + (c.get('text') or c.get('reasoning') or '')[:2000])
        elif t == 'tool-call':
            parts.append(f"-> tool call `{c.get('toolName') or c.get('name')}` "
                         f"{json.dumps(c.get('input') or c.get('arguments'), ensure_ascii=False)[:2000]}")
        else:
            parts.append(f'({t})')
    return '\n'.join(p for p in parts if p)


def skill_name(arguments) -> str:
    """The skill a `skill` tool call loads."""
    try:
        args = json.loads(arguments) if isinstance(arguments, str) else (arguments or {})
        return str(args.get('name') or args.get('skill') or '?')
    except (ValueError, AttributeError):
        return '?'


def facts(evs: list[dict]) -> dict:
    """What a session did, counted: {steps, tools: {name: calls}, skills: {name: loads}, tool_errors: [{step, tool,
    error}], offered: [tool names it was offered], end: its last turn's end, infra_error: why it ended when that was
    a provider's failure and not its own doing}."""
    res: dict = {'steps': 0, 'tools': {}, 'skills': {}, 'tool_errors': [], 'offered': [], 'end': None, 'infra_error': None}
    names: dict = {}
    skill_calls: dict = {}
    offered: list[str] = []
    for e in evs:
        t, d = e.get('type'), e.get('data') or {}
        if not isinstance(d, dict):
            continue
        if t == 'step/start':
            res['steps'] += 1
        elif t == 'request/header':
            for x in (d.get('header') or {}).get('tools') or []:
                if isinstance(x, dict) and x.get('name') and x['name'] not in offered:
                    offered.append(x['name'])
        elif t == 'tool/call':
            name = d.get('name')
            names[d.get('callId')] = name
            res['tools'][name] = res['tools'].get(name, 0) + 1
            if name == 'skill':
                skill_calls[d.get('callId')] = skill_name(d.get('arguments'))
        elif t == 'tool/result':
            m = d.get('message') or {}
            sk = skill_calls.pop(m.get('toolCallId'), None)
            if sk is not None and not m.get('isError'):         # a skill is loaded when its call succeeded
                res['skills'][sk] = res['skills'].get(sk, 0) + 1
            if m.get('isError'):
                res['tool_errors'].append({'step': d.get('step'), 'tool': names.get(m.get('toolCallId'), '?'),
                                           'error': _text(m.get('content'))[:300]})
        elif t == 'turn/end':
            res['end'] = d.get('reason') if isinstance(d.get('reason'), dict) else {'kind': str(d.get('reason'))}
    res['offered'] = offered
    end = res['end'] or {}
    err = end.get('error') or {}
    if end.get('kind') == 'error' and isinstance(err, dict) and infra_code(err.get('code')):
        res['infra_error'] = f"{err['code']}: {err.get('message', '')}".strip()
    return res


def markdown(evs: list[dict]) -> str:
    """A session as text: its tools, its system prompt, every message, tool call and result in order."""
    out = []
    tools: list[str] | None = None
    for e in evs:
        t, d = e.get('type', ''), e.get('data') or {}
        if not isinstance(d, dict):
            continue
        msg = d.get('message')
        if t == 'request/header':
            now = [x.get('name') for x in ((d.get('header') or {}).get('tools') or []) if isinstance(x, dict)]
            if tools is None:
                out.append(f'## tools ({len(now)})\n\n' + ', '.join(f'`{n}`' for n in now))
            elif now != tools:
                added, gone = [n for n in now if n not in tools], [n for n in tools if n not in now]
                out.append('## tools changed\n\n' + '; '.join(x for x in (
                    'added ' + ', '.join(f'`{n}`' for n in added) if added else '',
                    'removed ' + ', '.join(f'`{n}`' for n in gone) if gone else '') if x))
            tools = now
        elif t == 'system/message':
            text = _text((msg or {}).get('content'))
            if len(text) > MAX_SYSTEM:
                text = text[:MAX_SYSTEM] + f'\n... [{len(text) - MAX_SYSTEM} more characters]'
            out.append('## system\n\n' + text)
        elif t == 'user/message':
            src = (d.get('source') or {}).get('kind') if isinstance(d.get('source'), dict) else None
            out.append('## user' + (f' ({src})' if src and src != 'user' else '') + '\n\n' + _text((msg or d).get('content')))
        elif t == 'developer/message':
            out.append('## developer\n\n' + _text((msg or {}).get('content')))
        elif t == 'assistant/message':
            out.append(f"## assistant (step {d.get('step')})\n\n" + (_text((msg or {}).get('content')) or _text(d.get('content'))))
        elif t == 'tool/call':
            out.append(f"### tool call `{d.get('name')}`\n\n```\n{str(d.get('arguments'))[:4000]}\n```")
        elif t == 'tool/result':
            body = _text((msg or {}).get('content'))
            if len(body) > MAX_RESULT:
                body = body[:MAX_RESULT] + f'\n... [{len(body) - MAX_RESULT} more characters]'
            out.append(f"### tool result{' (error)' if (msg or {}).get('isError') else ''}\n\n```\n{body}\n```")
        elif t == 'turn/end':
            out.append(f"## turn end: {json.dumps(d.get('reason'), ensure_ascii=False)[:500]}")
    return '\n\n'.join(out) + '\n'
