"""The facts the engine writes for a proposer: counted, never judged.

    <step-dir>/digest.json, digest.md      one step: for each of its tasks, which task it was, what verify_last left,
                                           how many model steps the session took, how often it called each tool and
                                           loaded each skill, its tool errors, how it ended
    history.json, history.md               evolve steps: for each plugin tool and skill since it first appeared, how
                                           many tasks used it in each step; for each task its reward in each step
                                           and what its verify_last said the session delivered (`summary`); between
                                           every two steps how many tasks' rewards rose and how many fell.
                                           A step proposer has the history of its own cycle's steps (in its step:
                                           proposer/engine/, shown to it as /runs-data/evolve-steps/history.md);
                                           the outer proposer the history of every cycle, with the cycles' branches
                                           (evolve-steps/history.*)
    validate-steps/validation.json, .md    the outer proposer's: every cycle's validation: what was validated, the
                                           scores its reports give, which checkpoint was kept, and each validate
                                           task's results

What a number means, and what to change because of it, is the proposer's to work out; it reads the sessions
themselves with `ae-transcript`.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from .taskconf import NATIVE_TOOL_NAMES
from .util import RUNTIME, read_json, read_jsonl, utcnow, write_json, write_text

sys.path.insert(0, str(RUNTIME / 'lib'))
import aerules  # noqa: E402
import aetranscript  # noqa: E402

RESULT_INLINE = 3000        # a verify_last/result.json this small is shown in the digest as it is
SUMMARY_MAX = 16            # what a verify_last says the session delivered (`summary`): one line, this long at most
STEP_DIR = re.compile(r'^step-[1-9][0-9]*$')


def session_facts(dsh_home: Path) -> dict:
    """The counted facts of the session a dsh home was made for ({} when it left no log)."""
    try:
        s = aetranscript.main_session(dsh_home)
    except Exception:  # noqa: BLE001
        s = None
    if s is None:
        return {}
    f = aetranscript.facts(s['events'])
    f['session'] = s['id']
    return f


def verify_summary(verify_dir: Path) -> dict:
    """What verify_last left: its files, and result.json itself when it is a small JSON file (a task decides what
    it writes; result.json is the usual place of its verdict)."""
    files = sorted(str(f.relative_to(verify_dir)) for f in verify_dir.rglob('*')
                   if f.is_file() and not f.name.startswith('.')) if verify_dir.is_dir() else []
    res: dict = {'files': files[:50]}
    r = verify_dir / 'result.json'
    try:
        if r.is_file() and r.stat().st_size <= RESULT_INLINE:
            res['result'] = json.loads(r.read_text())
    except (OSError, ValueError):
        pass
    return res


def result_summary(verify_dir: Path) -> str | None:
    """`summary` of a task's verify_last/result.json: a few characters a task's verification may give of what the
    session delivered (the option it chose, a number), shown beside the reward in the history. A string, or a number
    as its text; its line breaks become spaces, and it is cut to SUMMARY_MAX characters. None: it gives none."""
    try:
        data = json.loads((Path(verify_dir) / 'result.json').read_text())
    except (OSError, ValueError):
        return None
    s = data.get('summary') if isinstance(data, dict) else None
    if isinstance(s, bool) or not isinstance(s, (str, int, float)):
        return None
    s = re.sub(r'\s', ' ', str(s)).strip()[:SUMMARY_MAX].rstrip()
    return s or None


def skills_available(tree: Path) -> dict[str, str]:
    """{skill: plugin directory} of the skills a task session of a checkpoint may load."""
    res = {}
    for rel in aerules.task_plugins(tree):
        for name in aerules.skills_of(Path(tree) / rel):
            res.setdefault(name, rel)
    return res


def task_entry(name: str, task_id: str, task_dir: Path, meta: dict) -> dict:
    """One task of a step, for the digest."""
    f = session_facts(task_dir / 'dsh_home')
    tools = f.get('tools') or {}
    return {'task': name, 'task_id': task_id, 'dir': meta.get('dir'), 'user': meta.get('user'),
            'exit_code': meta.get('exit_code'), 'verify_exit_code': meta.get('verify_exit_code'),
            'environment_reward': meta.get('environment_reward'),
            'verify_last': verify_summary(task_dir / 'verify_last'),
            'session': f.get('session'), 'steps': f.get('steps', 0), 'end': f.get('end'),
            'infra_error': meta.get('infra_error') or f.get('infra_error'),
            'tools': tools, 'skills': f.get('skills') or {}, 'tool_errors': (f.get('tool_errors') or [])[:40],
            'offered': [t for t in f.get('offered') or [] if t not in NATIVE_TOOL_NAMES],
            'service_problems': meta.get('service_problems') or {}}


def overview(entries: list[dict]) -> list[str]:
    """The top of a digest.md: a line a task, and how many tasks used each plugin tool and skill (a step may have a
    thousand tasks; their sections follow)."""
    md = ['## Overview', '',
          'A line a task; its own section below has the rest. `infra`: its session ended on a failure of the '
          'infrastructure, not of the task or the plugins.', '',
          '| task | task id | reward | model steps | exit | tool errors | infra |', '|---|---|---|---|---|---|---|']
    for e in entries:
        r = e.get('environment_reward')
        infra = str(e.get('infra_error') or '').split(':')[0].replace('|', '/')[:40]
        md.append(f'| {e["task"]} | `{e["task_id"]}` | {"none" if r is None else r} | {e.get("steps", 0)} | '
                  f'{e.get("exit_code")} | {len(e.get("tool_errors") or [])} | {infra} |')

    def used(key: str, native: bool) -> str:
        by: dict[str, list[int]] = {}
        for e in entries:
            for name, n in (e.get(key) or {}).items():
                if key == 'skills' or (name in NATIVE_TOOL_NAMES) == native:
                    by.setdefault(name, [0, 0])
                    by[name][0] += 1
                    by[name][1] += n
        return ', '.join(f'`{k}` {t} ({n})' for k, (t, n) in sorted(by.items(), key=lambda kv: (-kv[1][0], kv[0]))) or 'none'
    return md + ['', 'How many tasks used each, and in brackets how often in all:', '',
                 f'- plugin tools: {used("tools", False)}', f'- skills: {used("skills", False)}',
                 f'- native tools: {used("tools", True)}', '']


def write_digest(step_dir: Path, head: dict, entries: list[dict], skills: dict[str, str], services: dict) -> dict:
    """<step-dir>/digest.{json,md}. `head`: run, step, kind, commit; `skills`: the skills a session could load;
    `services`: the plugin services that did not run as they should."""
    offered = sorted({t for e in entries for t in e['offered']})
    data = {**head, 'written_at': utcnow(), 'tasks': entries, 'plugin_tools_offered': offered,
            'skills_available': skills, 'services': services}
    write_json(step_dir / 'digest.json', data)
    rewards = [e.get('environment_reward') or 0 for e in entries]
    full, none = sum(1 for r in rewards if r == 1), sum(1 for r in rewards if r == 0)
    md = [f'# {head["run"]} / {head["step"]}: what its sessions did', '',
          f'Checkpoint `{head["commit"][:12]}`. {len(entries)} task(s). Each task\'s directory holds `verify_last/`, '
          '`workdir/` and `dsh_home/`; `ae-transcript <directory>` prints its session.', '',
          f'The reward of the step: {(sum(rewards) / len(rewards) if rewards else 0):.4f}, the mean of the tasks\' '
          f'`environment_reward` (0 to 1, in their `verify_last/result.json`; a task without one counts as 0): '
          f'{full} of {len(entries)} task(s) have 1, {none} have 0, {len(entries) - full - none} are between (what a '
          'task\'s verify_last gives a reward for is the task\'s own rule).', '']
    md += overview(entries)
    for e in entries:
        md.append(f'## {e["task"]}: `{e["task_id"]}`')
        md.append(f'- directory: `{e["dir"]}`')
        md.append(f'- session: {e["steps"]} model step(s), exit {e["exit_code"]}'
                  + (f', ended {json.dumps(e["end"], ensure_ascii=False)[:200]}' if e.get('end') else ''))
        if e.get('infra_error'):
            md.append(f'- it ended on a failure of the infrastructure, not of the task or the plugins: {e["infra_error"]}')
        v = e['verify_last']
        r = e.get('environment_reward')
        md.append(f'- verify_last: exit {e["verify_exit_code"]}; environment_reward: '
                  + ('none (counts as 0)' if r is None else str(r)) + f'; files: {", ".join(v["files"]) or "none"}')
        if 'result' in v:
            md.append(f'- verify_last/result.json: `{json.dumps(v["result"], ensure_ascii=False)[:RESULT_INLINE]}`')
        native = {k: n for k, n in e['tools'].items() if k in NATIVE_TOOL_NAMES}
        plugin = {k: n for k, n in e['tools'].items() if k not in NATIVE_TOOL_NAMES}
        md.append('- plugin tools called: ' + (', '.join(f'{k} x{n}' for k, n in sorted(plugin.items())) or 'none'))
        md.append('- native tools called: ' + (', '.join(f'{k} x{n}' for k, n in sorted(native.items())) or 'none'))
        md.append('- skills loaded: ' + (', '.join(f'{k} x{n}' for k, n in sorted(e['skills'].items())) or 'none'))
        if e['tool_errors']:
            md.append(f'- {len(e["tool_errors"])} tool error(s): ' + ' | '.join(
                f'step {x["step"]} {x["tool"]}: {x["error"][:120]}' for x in e['tool_errors'][:8]))
        if e['service_problems']:
            md.append(f'- its own services did not run: `{json.dumps(e["service_problems"], ensure_ascii=False)[:600]}`')
        md.append('')
    unused_tools = [t for t in offered if not any(t in e['tools'] for e in entries)]
    unused_skills = [s for s in sorted(skills) if not any(s in e['skills'] for e in entries)]
    md += ['## Offered and not used in this step', '',
           'Plugin tools no session called: ' + (', '.join(f'`{t}`' for t in unused_tools) or 'none'),
           'Skills no session loaded: ' + (', '.join(f'`{s}`' for s in unused_skills) or 'none'), '']
    if services:
        md += ['## Plugin services that did not run as they should', '', '```', json.dumps(services, indent=1, ensure_ascii=False)[:4000], '```', '']
    write_text(step_dir / 'digest.md', '\n'.join(md))
    return data


# ---------------------------------------------------------------------- the history of the evolve steps
def _records(p, which: str = 'evolve') -> list[dict]:
    root = p.evolve_steps if which == 'evolve' else p.validate_steps
    recs = []
    for f in sorted(root.glob(f'run-*/run-*-record-{which}.json'), key=lambda f: int(f.parent.name.split('-')[1])):
        r = read_json(f)
        if isinstance(r, dict):
            recs.append(r)
    return recs


def mark(reward) -> str:
    """A task's reward in a step, as the history shows it: 1, 0, or a share to two places."""
    r = reward or 0
    return '1' if r == 1 else '0' if r == 0 else f'{r:.2f}'


def _moves(a: list[str], b: list[str]) -> tuple[int, int]:
    """(how many rose, how many fell) between two steps' marks of the same tasks; a task one of the two steps did
    not have, or whose session ended on the infrastructure there, is not counted."""
    up = down = 0
    for x, y in zip(a, b):
        try:
            d = float(y.split(':')[0]) - float(x.split(':')[0])
        except ValueError:
            continue
        up, down = up + (d > 1e-9), down + (d < -1e-9)
    return up, down


def build_history(p, run_id: str | None = None, steps: list[str] | None = None, dest: Path | None = None) -> dict:
    """history.{json,md} from the runs' evolve records, the steps' digests and the repository. For a step proposer:
    `steps` (step-<j>, ...) of the run `run_id`, its own cycle's, written into `dest`; nothing of another cycle is in
    it. Without `steps`: every evolve step, with the cycles and what became of them (evolve-steps/history.*: the
    outer proposer's)."""
    own = steps is not None
    kept = {(v['run_id'], c['idx']): c for v in _records(p, 'validate') for c in v.get('cycles') or []} if not own else {}
    cycles: dict[tuple[str, int], dict] = {}
    rows = []
    for rec in _records(p):
        if own and rec['run_id'] != run_id:
            continue
        for s in rec.get('steps') or []:
            name = f'step-{s["idx"]}'
            if own and name not in steps:
                continue
            label = f'{rec["run_id"]}/{name}'
            k = s.get('cycle') or 0
            c = cycles.setdefault((rec['run_id'], k), {'run': rec['run_id'], 'cycle': k, 'branch': s.get('branch') or '',
                                                       'base': s.get('commit_before'), 'tip': None, 'steps': []})
            c['steps'].append(label)
            c['tip'] = s.get('commit_after') or c['tip'] or s.get('commit_before')
            rows.append({'step': label, 'cycle': k, 'branch': s.get('branch') or '', 'commit_before': s.get('commit_before'),
                         'commit_after': s.get('commit_after'), 'tasks': s.get('tasks') or [], 'reward': s.get('reward'),
                         'proposer': (s.get('proposer') or {}).get('status'), 'status': s.get('status')})
    tree = []
    for (run, k), c in cycles.items():
        v = kept.get((run, f'cycle-{k}')) or {}
        state = ('kept: the next cycle started from its last checkpoint' if v.get('kept') == 'B' else
                 'dropped: the next cycle started where this one began' if v.get('kept') == 'A' else 'not validated yet')
        tree.append({**c, 'state': state})
    usage: dict = {'tools': {}, 'skills': {}}
    order: dict[tuple[str, int], list[str]] = {}            # (run, cycle) -> its steps, in order
    marks: dict[tuple[str, int], dict[str, dict[str, str]]] = {}       # (run, cycle) -> task id -> {step: what it got}
    for st in rows:
        run, step = st['step'].split('/')
        key = (run, st['cycle'])
        order.setdefault(key, []).append(step)
        if st['reward'] is None:                            # a step whose proposer has not ended: its tasks have
            ph = (read_json(p.evolve_steps / run / step / 'step.json') or {}).get('phases') or {}
            st['reward'] = (ph.get('tasks') or {}).get('reward')
        d = read_json(p.evolve_steps / run / step / 'digest.json')
        if not isinstance(d, dict):
            continue
        tasks = d.get('tasks') or []
        for t in tasks:
            if t.get('infra_error'):
                m = 'x'
            else:
                m = mark(t.get('environment_reward'))
                said = result_summary(p.evolve_steps / run / step / Path(t['dir']).name / 'verify_last') if t.get('dir') else None
                if said:
                    m += f':{said}'
            marks.setdefault(key, {}).setdefault(t.get('task_id') or '?', {})[step] = m
        for kind, names, field in (('tools', d.get('plugin_tools_offered') or [], 'tools'),
                                   ('skills', sorted(d.get('skills_available') or {}), 'skills')):
            for name in names:
                u = usage[kind].setdefault(name, {'since': st['step'], 'steps': {}})
                used = [t[field].get(name, 0) for t in tasks if t.get(field, {}).get(name)]
                u['steps'][st['step']] = {'tasks': len(used), 'calls': sum(used), 'of': len(tasks)}
                if kind == 'skills':
                    u['plugin'] = (d.get('skills_available') or {}).get(name)
    # a batch is done several steps running: what each of its tasks got in each of them, and between every two steps
    # how many rewards rose and how many fell
    batches = []
    for (run, k), by_task in marks.items():
        names = order[(run, k)]
        table = {tid: [got.get(step, '-') for step in names] for tid, got in by_task.items()}
        moves = [{'from': names[i], 'to': names[i + 1],
                  **dict(zip(('rose', 'fell'), _moves([r[i] for r in table.values()], [r[i + 1] for r in table.values()])))}
                 for i in range(len(names) - 1)]
        batches.append({'run': run, 'cycle': k, 'steps': names, 'tasks': table, 'moves': moves})
    data = {'written_at': utcnow(), 'steps': rows, 'usage': usage, 'batches': batches,
            **({} if own else {'cycles': tree})}
    out = Path(dest) if dest is not None else p.evolve_steps
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / 'history.json', data)
    write_text(out / 'history.md', render_history(data))
    return data


def render_history(h: dict) -> str:
    whole = 'cycles' in h
    md = ['# The evolve steps' + (' so far' if whole else ' this batch has had'), '',
          'Written by the engine before a proposer starts. Facts of the repository and of the sessions. A step\'s reward '
          'is the mean of its tasks\' `environment_reward` (0 to 1); a batch of tasks is done several steps running, '
          'each on the plugins as the step before left them.', '']
    if whole:
        md += ['## The cycles', '',
               'A cycle is a batch\'s steps on one branch. After them its last checkpoint is validated: kept, and the next '
               'cycle starts from it, or dropped, and the next cycle starts where this one began. A branch that was '
               'dropped is still in the repository (`git log <branch>`, `git show <branch>:<path>`), and its steps\' '
               'sessions are here. What the validations gave is in `/runs-data/validate-steps/validation.md`.', '']
        for c in h['cycles']:
            md.append(f'- {c["run"]} cycle {c["cycle"]}, `{c["branch"]}`: from `{(c["base"] or "")[:12]}` to '
                      f'`{(c["tip"] or "")[:12]}`, {len(c["steps"])} step(s) ({c["steps"][0]} .. {c["steps"][-1]}): '
                      f'**{c["state"]}**')
        md.append('')
    md += ['## The steps', '']
    for s in h['steps']:
        changed = s['commit_after'] and s['commit_after'] != s['commit_before']
        md.append(f'- `{s["step"]}`' + (f' (cycle {s["cycle"]})' if whole else '') + f': {len(s["tasks"])} task(s)'
                  + (f', reward {s["reward"]:.4f}' if isinstance(s.get('reward'), (int, float)) else '') + '; '
                  + ((f'commit `{s["commit_after"][:12]}`' if whole else 'a commit') if changed else 'no commit')
                  + (f' (proposer: {s["proposer"]})' if s.get('proposer') else '')
                  + f'; `/runs-data/evolve-steps/{s["step"]}/digest.md`')
    md += ['', '## Each task: its reward in each step', '',
           'A mark for each step of the batch, in their order: the task\'s reward (`1`, `0`, or a share such as `0.45`); '
           '`x`: its session ended on a failure of the infrastructure; `-`: the step did not have the task. Where the '
           'task\'s verification says what the session delivered, it follows the reward after a colon (`0:G`: the '
           'reward 0, and the session delivered G).', '']
    if not h.get('batches'):
        md.append('(none yet)')
    for b in h.get('batches') or []:
        md.append((f'{b["run"]} cycle {b["cycle"]} ' if whole else '') + f'({b["steps"][0]} .. {b["steps"][-1]}):')
        for m in b['moves']:
            md.append(f'- from {m["from"]} to {m["to"]}: {m["rose"]} task(s) rose, {m["fell"]} fell')
        md += [f'- `{tid}`: ' + ' '.join(got) for tid, got in b['tasks'].items()]
        md.append('')
    if md[-1] == '':
        md.pop()
    for kind, title in (('tools', 'Plugin tools'), ('skills', 'Skills')):
        md += ['', f'## {title}: how many tasks used each, step by step', '',
               'Since the first step whose sessions had it. `3/20 (7)`: 3 of the step\'s 20 tasks used it, 7 calls in all.', '']
        items = h['usage'][kind]
        if not items:
            md.append('(none yet)')
        for name in sorted(items):
            u = items[name]
            cells = [f'{st.split("/")[1] if st.split("/")[0] == u["since"].split("/")[0] else st}: {v["tasks"]}/{v["of"]} ({v["calls"]})'
                     for st, v in u['steps'].items()]
            idle = 0
            for v in reversed(list(u['steps'].values())):
                if v['tasks']:
                    break
                idle += 1
            md.append(f'- `{name}`' + (f' ({u["plugin"]})' if u.get('plugin') else '') + f', since {u["since"]}: '
                      + '; '.join(cells[-12:]) + (f' -- unused for the last {idle} step(s)' if idle >= 2 else ''))
    return '\n'.join(md) + '\n'


# ---------------------------------------------------------------------- the validations (the outer proposer's)
def _scores(s: dict | None) -> str:
    return ', '.join(f'{b} {100 * v:.1f}' for b, v in (s or {}).items()) or 'no scores in its report'


def build_validation(p) -> dict:
    """validate-steps/validation.{json,md}: every cycle's validation, from the runs' validate records and the
    validation results. A result belongs to a checkpoint's task tree: what a task session sees of it."""
    results: dict[str, dict[str, list[dict]]] = {}          # task tree -> task id -> its results, in their order
    for r in read_jsonl(p.validations):
        results.setdefault(r['tree'], {}).setdefault(r['task_id'], []).append(
            {'repeat': r.get('repeat'), 'environment_reward': r.get('environment_reward'), 'dir': '/' + r['dir']})
    runs = []
    for rec in _records(p, 'validate'):
        cycles, columns = [], []                            # columns: the task trees validated, in their order
        for c in rec.get('cycles') or []:
            if c.get('validate') != 'done':
                continue
            if c['idx'] == 'cycle-0':
                cycles.append({'cycle': 0, 'start': c['a'], 'tree': c.get('tree'), 'scores': c.get('scores')})
                columns.append(('cycle-0', c.get('tree')))
                continue
            sc = c.get('scores') or {}
            cycles.append({'cycle': int(c['idx'].split('-')[1]), 'branch': c.get('branch'), 'a': c['a'], 'b': c.get('b'),
                           'a_tree': c.get('a_tree'), 'b_tree': c.get('b_tree'), 'scores_a': sc.get('A'),
                           'scores_b': sc.get('B'), 'kept': c.get('kept'), 'kept_commit': c.get('kept_commit'),
                           'outer': (c.get('outer') or {}).get('status')})
            # (A's results are a column of an earlier cycle: the checkpoint that cycle kept. Not so when it was validated
            # again because the judges are others than then: its results under these judges are a column of their own)
            if c.get('a_tree') and c['a_tree'] not in [tr for _n, tr in columns]:
                columns.append((f'{c["idx"]} A', c['a_tree']))
            if c.get('b_tree') and c.get('b_tree') != c.get('a_tree'):
                columns.append((f'{c["idx"]} B', c['b_tree']))
        tasks = {t: [results.get(tree, {}).get(t, []) for _name, tree in columns] for t in rec.get('validate_tasks') or []}
        runs.append({'run': rec['run_id'], 'repeats': rec.get('validate_repeats'), 'cycles': cycles,
                     'columns': [{'name': n, 'tree': tr} for n, tr in columns], 'tasks': tasks})
    data = {'written_at': utcnow(), 'runs': runs}
    p.validate_steps.mkdir(parents=True, exist_ok=True)
    write_json(p.validate_steps / 'validation.json', data)
    write_text(p.validate_steps / 'validation.md', render_validation(data))
    return data


def render_validation(v: dict) -> str:
    md = ['# The validations so far', '',
          'Written by the engine after every validation. Before a run\'s first cycle the checkpoint it starts from is '
          'put to the validate tasks (cycle 0). After a cycle\'s steps its last checkpoint (B) is put to them, and it '
          'is compared with the checkpoint the cycle began at (A): the one that is kept is where the next cycle starts. '
          'A score is a kind of task\'s, in points (0 to 100), as the run\'s report gives it. A result belongs to what a '
          'task session sees of a checkpoint, so A is not done again: it is what an earlier validation kept.', '']
    for r in v['runs']:
        md += [f'## {r["run"]}', '']
        for c in r['cycles']:
            if c['cycle'] == 0:
                md.append(f'- cycle 0: the start `{c["start"][:12]}`: {_scores(c.get("scores"))}')
                continue
            md.append(f'- cycle {c["cycle"]} (`{c["branch"]}`): A `{c["a"][:12]}`: {_scores(c.get("scores_a"))}; '
                      f'B `{(c.get("b") or "")[:12]}`: {_scores(c.get("scores_b"))}; **{c.get("kept")} is kept**'
                      + (f' (`{c["kept_commit"][:12]}`)' if c.get('kept_commit') else '')
                      + (f'; the outer proposer: {c["outer"]}' if c.get('outer') else ''))
        cols = r['columns']
        md += ['', f'### {r["run"]}: each validate task', '',
               'A column for each checkpoint that was validated; in a cell the rewards of the task\'s repeats there '
               f'({r.get("repeats")} a checkpoint). Their sessions: `validation.json` has each result\'s directory '
               '(`ae-transcript <directory>`).', '',
               '| task | ' + ' | '.join(c['name'] for c in cols) + ' |', '|---|' + '---|' * len(cols)]
        for tid, cells in r['tasks'].items():
            md.append(f'| `{tid}` | ' + ' | '.join(' '.join(mark(x.get('environment_reward')) for x in cell) or '-'
                                                   for cell in cells) + ' |')
        md.append('')
    return '\n'.join(md) + '\n'


def cycle_facts(run_id: str, k: int, f: dict, ckpt: str, branch: str) -> str:
    """What the outer proposer's prompt says of the cycle it comes after (the engine's facts of it)."""
    steps = f.get('steps') or []
    sc = f.get('scores') or {}
    lines = [f'Cycle {k} of {run_id} had the step(s) ' + ', '.join(
                 f'`{s["step"]}` (reward {s["reward"]:.4f}; ' + (f'commit `{s["commit"][:12]}`' if s.get('commit') else 'no commit') + ')'
                 if isinstance(s.get('reward'), (int, float)) else f'`{s["step"]}`' for s in steps)
             + f' on the branch `{f.get("cycle_branch")}`: from `{(f.get("a") or "")[:12]}` (A) to `{(f.get("b") or "")[:12]}` (B).',
             f'On the validate tasks, in points: A: {_scores(sc.get("A"))}. B: {_scores(sc.get("B"))}. '
             + (f'The checkpoint the run started from: {_scores(f.get("start_scores"))}. ' if f.get('start_scores') else '')
             + ('B was kept: the next cycle goes on from what this one made.' if f.get('kept') == 'B' else
                'A was kept: this cycle\'s commits were dropped, and the next cycle begins where this one began.'),
             f'The next cycle starts from `{ckpt[:12]}`, on the branch `{branch}`: your commit, if you make one, is its '
             'first.',
             'Every cycle\'s validation, and each validate task\'s results, are in '
             '`/runs-data/validate-steps/validation.md`; every cycle\'s evolve steps in '
             '`/runs-data/evolve-steps/history.md`.']
    return '\n\n'.join(lines)
