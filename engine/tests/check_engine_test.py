#!/usr/bin/python3
"""Check what tests/run_engine_test.sh left in processes/engine-test: every mechanism of the engine by its traces.

  /usr/bin/python3 engine/tests/check_engine_test.py [-v]

One line a failed check, a count at the end; exit code 1 when a check failed.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ENGINE / 'runtime/lib'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import aerules  # noqa: E402
import aetranscript  # noqa: E402
import engine_test_scripts  # noqa: E402
from ae import gitx, rawres  # noqa: E402
from ae.process import Process  # noqa: E402
from ae.util import MAX_TASK_USERS, read_json, read_jsonl  # noqa: E402

VERBOSE = '-v' in sys.argv
p = Process('engine-test')


def part(name: str, ext: str) -> Path:
    """What run_engine_test.sh kept of one of its parts (its log, what it left): beside the run's own log."""
    return p.reproduce / name.split('.')[0] / 'run' / f'test-{name}.{ext}'


EVO = p.evolve_steps / 'run-1'
EVA = p.evaluate_steps / 'run-1'
failed: list[str] = []
count = 0


def check(name: str, ok, detail: object = '') -> bool:
    global count
    count += 1
    if not ok:
        failed.append(name)
        print(f'FAIL {name}' + (f': {str(detail)[:600]}' if detail != '' else ''))
    elif VERBOSE:
        print(f'ok   {name}')
    return bool(ok)


def text(path: Path) -> str:
    try:
        return Path(path).read_text(errors='replace')
    except OSError:
        return ''


def probes(path: Path) -> dict[str, tuple[str, str]]:
    res = {}
    for line in text(path).split('\n'):
        parts = line.split('\t')
        if len(parts) >= 3:
            res[parts[0]] = (parts[1], parts[2])
    return res


def session_text(d: Path, which: int = 0) -> str:
    """The rendered trajectory of a session of a step directory (its first session, or its which-th)."""
    ss = [s for s in aetranscript.sessions(d / 'dsh_home') if not s['subagent']]
    return aetranscript.markdown(ss[which]['events']) if len(ss) > which else ''


def system_prompt(d: Path, which: int = 0) -> str:
    t = session_text(d, which)
    return t.split('\n## user', 1)[0]


def tools_of(d: Path, which: int = 0) -> str:
    """The tools a session's model was offered: the line the transcript gives them in."""
    m = re.search(r'(?m)^## tools \(\d+\)\n\n(.*)$', session_text(d, which))
    return m.group(1) if m else ''


def git(*args: str) -> str:
    return gitx.git(p.plugins, *args)


# ------------------------------------------------------------------------------------------- the invocations
EXPECTED = {'run-1.1': 3, 'run-1.2': 3, 'run-1.3': 3, 'run-1.4': 3, 'run-1.5': 130, 'run-1.6': 3, 'run-1.7': 3, 'run-1.8': 0,
            'run-2': 0, 'run-3': 0, 'run-4': 0, 'run-5.1': 3, 'run-5.2': 0, 'run-6.1': 3, 'run-6.2': 0, 'run-7.1': 3, 'run-7.2': 3,
            'run-7.3': 3, 'run-7.4': 3, 'run-7.5': 0, 'run-8': 0, 'run-9': 0, 'run-10': 0, 'run-11': 1, 'run-12': 0, 'run-13': 0}
for name, want in EXPECTED.items():
    r = read_json(part(name, 'json')) or {}
    check(f'{name}: exit code {want}', r.get('exit') == want, f'{r.get("exit")}; {text(part(name, "log"))[-900:]}')
    check(f'{name}: nothing of the cluster is left on the host', r.get('left') == {
        'containers': 0, 'networks': 0, 'chains': 0, 'cgroups': 0, 'clusters': 0, 'mounts': 0}, r.get('left'))
log = {name: text(part(name, 'log')) for name in EXPECTED}
told = {name: re.findall(r'for the person \(no Lark webhook\): (.*)', log[name]) for name in EXPECTED}
check('part 1 validates the checkpoint the run starts from and stops', 'cycle 0: validating' in log['run-1.1']
      and 'breakpoint cycle-0:validate' in log['run-1.1'] and 'step-1 (cycle 1' not in log['run-1.1'])
check('the person is told what a validation gave (in the log; no webhook in a test)',
      told['run-1.1'] == ['engine-test run-1 cycle-0 validate：起点 engine test 62.5；继续跑'], told['run-1.1'])
check('a run that stops at a breakpoint tells the person nothing of it', not any('breakpoint' in x for xs in told.values() for x in xs))
check('part 2 does not validate the start again, and stops after step-1\'s tasks', 'breakpoint step-1:tasks' in log['run-1.2']
      and 'validating' not in log['run-1.2'] and 'proposer' not in log['run-1.2'].split('breakpoint')[0].split('task-1 (')[-1])
check('part 3 goes on after the tasks and does not run them again', 'step-1: goes on after its phase(s) tasks' in log['run-1.3']
      and log['run-1.3'].count('task-1 (task_arith_sum-csv)') == 1)
check('part 3 validates cycle 1: where it began is not done again, its last checkpoint is kept',
      'has 2 result(s) for every validate task already' in log['run-1.3'] and 'cycle 1: the validation keeps B' in log['run-1.3']
      and 'breakpoint cycle-1:validate' in log['run-1.3'], [ln for ln in log['run-1.3'].splitlines() if 'cycle 1' in ln][:6])
check('the person is told which checkpoint was kept and how it stands against the start',
      told['run-1.3'][-1:] == ['engine-test run-1 cycle-1 validate：留 B；相对起点 engine test +37.5；继续跑'], told['run-1.3'])
check('part 4: the outer proposer\'s commit is refused, the next one\'s is taken, and the run stops after it',
      'cycle 1: the engine does not take the outer proposer\'s commit' in log['run-1.4'] and 'cycle 1: the outer proposer committed' in log['run-1.4']
      and 'breakpoint cycle-1:outer' in log['run-1.4'] and 'task-1 (' not in log['run-1.4'])
check('part 5 is killed and takes its cluster down', 'interrupted' in log['run-1.5'] and 'tearing down' in log['run-1.5']
      and 'cycle 2: run-1_cycle-2 starts at' in log['run-1.5'])
killed = read_json(part('run-1.5', 'json')) or {}
check('a killed run stops its sessions at once', killed.get('seconds_to_stop', 999) < 30
      and 'task-1 (task_shell_whoami)' not in log['run-1.5'].split('step-3 (cycle 2')[-1], killed)
check('part 6 goes on in step-3\'s tasks: the task done before the kill is kept, the other one is done again',
      'step-3: its tasks go on: 1 of 2 done before are kept; 1 done again (task-1;' in log['run-1.6']
      and 'step-3 has an earlier attempt' not in log['run-1.6'],
      [ln for ln in log['run-1.6'].splitlines() if 'step-3' in ln][:6])
check('part 6 stops after step-4, before its cycle is validated', 'breakpoint step-4:propose' in log['run-1.6'] and 'cycle 2: validating' not in log['run-1.6'])
check('part 7 does step-4\'s propose phase again', 'step-4: its phase propose is done again' in log['run-1.7']
      and 'breakpoint step-4:propose' in log['run-1.7'] and 'task-1 (task_shell_whoami)' not in log['run-1.7'])
check('part 8, told to finish while cycle 2 is under way: the cycle is validated, where it began is kept, no outer proposer follows',
      '--finish cycle' in log['run-1.8'] and 'cycle 2: the validation keeps A' in log['run-1.8'] and 'outer proposer' not in log['run-1.8']
      and told['run-1.8'][:1] == ['engine-test run-1 cycle-2 validate：留 A；相对起点 engine test +37.5；继续跑'], told['run-1.8'])
check('part 8 then compares what was kept with the frontier, and the run ends', 'c1: evaluating' in log['run-1.8']
      and 'c1: + : the frontier moves' in log['run-1.8'] and 'run-1 is done' in log['run-1.8'])
check('the services are made anew when the kind of step changes', 'all made anew: the kind of step changed' in log['run-1.3']
      and 'all made anew: the kind of step changed' in log['run-1.8'])
check('service images are loaded from their tars', 'service image ae/engine-test/plugin/calc_mcp' in log['run-1.1']
      and 'service image ae/engine-test/static/static_scripted-llm_llm' in log['run-1.1']
      and 'service image ae/engine-test/task/shop' in log['run-1.5'])
check('the image of a service that no longer runs is removed, and made again when its checkpoint runs again',
      'image(s) of services that no longer run removed' in log['run-1.8']
      and 'service image ae/engine-test/plugin/wordstats_echo' in log['run-1.8'].split('image(s) of services that no longer run removed')[-1],
      [ln for ln in log['run-1.8'].splitlines() if 'image' in ln][:8])
have = set(subprocess.run(['docker', 'images', '--format', '{{.Repository}}', 'ae/engine-test/plugin/*'], capture_output=True, text=True).stdout.split())
check('the host keeps the images of the frontier\'s services', have == {f'ae/engine-test/plugin/{x}' for x in ('calc_mcp', 'keyed_api', 'wordstats_echo')}, have)
run_log = text(p.reproduce / 'run-1/run/run.log')
check('the run\'s log is kept with its scripts', run_log.count('===== ') == 8 and 'run-1 is done' in run_log, run_log.count('===== '))

# ---- the large directories: links to where a host keeps them (AE_TEST_SHARED), or the process's own
large = p.large_dirs()
m_shared = re.search(r'AE_TEST_SHARED=(\S+)', text(p.reproduce / 'init/init.sh'))
SHARED = Path(m_shared[1]) if m_shared else None
if SHARED:
    names = dict(zip(large, ('raw_resources', 'datasets', 'blobs')))
    check('the process\'s large directories are links to where the large files are',
          all(d['link'] == str(SHARED / f'engine-test_{names[rel]}') and d['there'] for rel, d in large.items()), large)
    check('what the runs wrote there is where the links lead',
          os.path.samefile(p.raw / 'index.json', SHARED / 'engine-test_raw_resources/index.json')
          and len(list((SHARED / 'engine-test_blobs').iterdir())) >= 3, sorted(x.name for x in SHARED.glob('engine-test_*')))
    check('the link is not the repository\'s: git does not see it', gitx.git(p.plugins, 'ls-files', '--', 'blobs') == ''
          and 'blobs' not in gitx.git(p.plugins, 'status', '--porcelain', '--ignored=no'), gitx.git(p.plugins, 'status', '--porcelain'))
else:
    check('the process\'s large directories are its own', all(d['link'] is None and d['mount'] is None and d['there'] for d in large.values()), large)
check('a run says at its start where they are', run_log.count('the large directories: raw_resources') == 8
      and 'not there' not in run_log, re.findall(r'the large directories: .*', run_log)[:1])

# ------------------------------------------------------------------------------------------- the records
VAL = p.validate_steps / 'run-1'
evo = read_json(EVO / 'run-1-record-evolve.json') or {}
val = read_json(VAL / 'run-1-record-validate.json') or {}
ev = read_json(EVA / 'run-1-record-evaluate.json') or {}
steps = {s['idx']: s for s in evo.get('steps', [])}
cycles = {c['idx']: c for c in val.get('cycles', [])}
check('evolve record: done, 4 steps', evo.get('status') == 'done' and sorted(steps) == ['1', '2', '3', '4'], evo.get('status'))
check('evolve record: the documented keys', {'run_id', 'evolve_tasks', 'static_plugins', 'static_plugins_commits', 'batch_size', 'cycle_steps',
                                            'frontier_before', 'steps', 'frontier_after'} <= set(evo), sorted(evo))
check('evolve record: no word of the evaluations or of the validations', all(
    x not in json.dumps(evo).lower() for x in ('evaluat', 'validat', 'compare_result', 'kept')))
c0 = p.configs['initial_frontier']
if len(steps) == 4:
    s1, s2, s3, s4 = (steps[i] for i in '1234')
    check('a cycle is two steps on one batch; the next cycle has the next batch', [s['tasks'] for s in (s1, s2, s3, s4)] == [
        ['task_arith_sum-csv', 'task_text_word-count']] * 2 + [['task_shell_whoami', 'task_shop_basket-total']] * 2
        and [(s.get('cycle'), s.get('batch')) for s in (s1, s2, s3, s4)] == [(1, 1), (1, 1), (2, 2), (2, 2)],
          [(s.get('cycle'), s.get('batch')) for s in (s1, s2, s3, s4)])
    check('a step\'s reward is the mean of its tasks\' rewards: in step-2 one task is half right',
          [s.get('reward') for s in (s1, s2, s3, s4)] == [1.0, 0.75, 1.0, 1.0], [s.get('reward') for s in (s1, s2, s3, s4)])
    check('branches: a cycle a branch', [s['branch'] for s in (s1, s2, s3, s4)] == ['run-1_cycle-1'] * 2 + ['run-1_cycle-2'] * 2)
    check('step-1 starts at the initial frontier and commits', s1['commit_before'] == c0 and s1['commit_after'] != c0)
    check('step-1: the second proposer committed', s1['proposer'].get('status') == 'committed' and s1['proposer'].get('attempts') == 2, s1['proposer'])
    check('step-1: its request is in the record', s1['proposer'].get('requests') == [{'id': 'demo-big-source', 'get': 1}], s1['proposer'])
    check('step-2 starts where step-1 ended and commits', s2['commit_before'] == s1['commit_after'] and s2['commit_after'] != s2['commit_before']
          and s2['proposer'].get('attempts') == 1, s2['proposer'])
    check('step-3: refused, then repaired by the second proposer', s3['proposer'].get('status') == 'committed'
          and s3['proposer'].get('attempts') == 2 and s3['commit_after'] != s3['commit_before'], s3['proposer'])
    check('step-4: no commit, no evolution', s4['commit_after'] == s4['commit_before'] == s3['commit_after']
          and s4['proposer'].get('status') == 'no commit' and s4['proposer'].get('attempts') == 2, s4['proposer'])
    c2, c3 = s2['commit_after'], s3['commit_after']
else:
    s1 = s2 = s3 = s4 = {}
    c2 = c3 = ''
check('validate record: done, the start and two cycles', val.get('status') == 'done' and sorted(cycles) == ['cycle-0', 'cycle-1', 'cycle-2'],
      (val.get('status'), sorted(cycles)))
v0, v1, v2 = (cycles.get(f'cycle-{k}') or {} for k in (0, 1, 2))
cO = (v1.get('outer') or {}).get('commit') or ''
tt = p.task_tree
check('cycle 0: the checkpoint the run starts from, validated: every validate task twice', v0.get('a') == c0 and v0.get('validate') == 'done'
      and v0.get('scores') == {'all': 0.625} and [len(s['tasks']) for s in v0.get('steps', [])] == [2, 2], v0)
check('cycle 1: its last checkpoint is better on the validate tasks, and is kept', (v1.get('a'), v1.get('b'), v1.get('kept'), v1.get('kept_commit')) == (
    c0, c2, 'B', c2) and v1.get('scores') == {'A': {'all': 0.625}, 'B': {'all': 1.0}}, {k: v1.get(k) for k in ('a', 'b', 'kept', 'scores')})
check('cycle 1: only B is validated; A has its results from cycle 0', [s['commit'] for s in v1.get('steps', [])] == [c2] * 2, v1.get('steps'))
check('cycle 1: the outer proposer\'s first commit is refused, the second is taken, on the next cycle\'s branch',
      (v1.get('outer') or {}).get('status') == 'committed' and v1['outer'].get('attempts') == 2 and v1['outer'].get('branch') == 'run-1_cycle-2'
      and len(cO) == 40 and v1.get('next') == cO, v1.get('outer'))
check('the outer proposer\'s commit is one commit on what was kept, and the same checkpoint to a task session',
      bool(cO) and git('rev-parse', f'{cO}^') == c2 and tt(cO) == tt(c2) and tt(c2) != tt(c0), (cO[:12], c2[:12]))
check('cycle 2 starts at the outer proposer\'s commit', v2.get('a') == cO and s3.get('commit_before') == cO, (v2.get('a'), s3.get('commit_before')))
check('cycle 2: its last checkpoint is worse, so where it began is kept, and the cycle\'s commits are left behind',
      (v2.get('b'), v2.get('kept'), v2.get('kept_commit'), v2.get('next')) == (c3, 'A', cO, cO)
      and v2.get('scores') == {'A': {'all': 1.0}, 'B': {'all': 0.5}} and 'outer' not in v2, {k: v2.get(k) for k in ('b', 'kept', 'scores', 'outer')})
check('cycle 2: A is the outer proposer\'s commit, which was never validated itself: it has the results of what it stands on',
      [s['commit'] for s in v2.get('steps', [])] == [c3] * 2, v2.get('steps'))
vrows = [r for r in read_jsonl(p.validations) if r.get('run') == 'run-1']
check('validations: a result a (task tree, task, repeat), three checkpoints from run-1',
      sorted((r['tree'], r['task_id'], r['repeat']) for r in vrows) == sorted(
          (tt(c), t, n) for c in (c0, c2, c3) for t in ('task_val_v-plugins', 'task_val_v-constant') for n in (1, 2)) if c3 else False,
      [(r['tree'], r['task_id'], r['repeat']) for r in vrows][:6])
check('validations: a task that is scored has its share as its reward', sorted({(r['ckpt'], r['environment_reward']) for r in vrows
                                                                                if r['task_id'] == 'task_val_v-plugins'}) == sorted(
    [(c0, 0.25), (c2, 1), (c3, 1)]), sorted({(r['ckpt'][:6], r['environment_reward']) for r in vrows if r['task_id'] == 'task_val_v-plugins'}))
check('validations: their sessions are in the cycle\'s directory', all(
    r['dir'].startswith(f'runs-data/validate-steps/run-1/cycle-{r["cycle"]}/step-') and (p.dir / r['dir'] / 'verify_last/result.json').is_file()
    for r in vrows), [r['dir'] for r in vrows][:3])
check('the validation reports and what was decided are kept', sorted(f.name for f in (VAL / 'reports').glob('*.json')) == sorted(
    [f'cycle-0-{c0[:12]}.json', f'cycle-1-A-{c0[:12]}.json', f'cycle-1-B-{c2[:12]}.json', 'cycle-1-select.json',
     f'cycle-2-A-{cO[:12]}.json', f'cycle-2-B-{c3[:12]}.json', 'cycle-2-select.json']), sorted(f.name for f in (VAL / 'reports').glob('*.json')))
repA = read_json(VAL / 'reports' / f'cycle-2-A-{cO[:12]}.json') or {}
check('a validation report is of the checkpoint\'s task tree and of the validate tasks', repA.get('set') == 'validate' and repA.get('tree') == tt(c2)
      and repA.get('results') == 4 and (read_json(VAL / 'reports/cycle-2-select.json') or {}).get('verdict') == 'A' if cO else False, repA)
compares = {c['idx']: c for c in ev.get('compares', [])}
check('evaluate record: done, one compare, and how the run ended', ev.get('status') == 'done' and sorted(compares) == ['c1']
      and {k: (ev.get('finish') or {}).get(k) for k in ('how', 'cycle', 'candidate')} == {'how': 'cycle', 'cycle': 2, 'candidate': cO},
      (sorted(compares), ev.get('finish')))
if len(compares) == 1:
    k1 = compares['c1']
    check('the compare: what the last validation kept against the frontier: +, the frontier moves to it', k1.get('compare_result') == '+'
          and k1['frontier_before'] == c0 and k1['frontier_after'] == cO and k1.get('candidate') == cO,
          {k: k1.get(k) for k in ('compare_result', 'frontier_before', 'frontier_after')})
    check('the compare: step names c1-<n>, one checkpoint a step', [s['idx'] for s in k1['steps']] == [f'c1-{n}' for n in range(1, 10)]
          and [s['commit'] for s in k1['steps']] == [c0] * 5 + [cO] * 4, [(s['idx'], s['commit'][:6]) for s in k1['steps']])
    check('the compare: the evaluation that ended on a provider failure is run again', k1['steps'][3].get('infra_errors') == 1
          and k1['steps'][4]['tasks'] == ['task_flaky_provider'], k1['steps'][3:5])
    check('the compare: a report for each checkpoint', sorted(k1.get('report', {})) == sorted([c0, cO])
          and k1['report'][c0]['results'] == 7 and k1['report'][cO]['results'] == 7 and k1['report'][cO]['set'] == 'evaluate', k1.get('report'))
check('the records follow the frontier', evo.get('frontier_after') == cO and ev.get('frontier_after') == cO and val.get('frontier_after') == cO)
check('the reports are kept', sorted(f.name for f in (EVA / 'reports').glob('*.json')) == sorted(
    [f'c1-{c0[:12]}.json', f'c1-{cO[:12]}.json']), sorted(f.name for f in (EVA / 'reports').glob('*.json')))

# ------------------------------------------------------------------------------------------- the repository
check('the frontier is what cycle 1 left, with the outer proposer\'s change of the strategy', p.frontier() == cO)
check('run-0 is the initial checkpoint', gitx.rev(p.plugins, 'refs/heads/run-0') == c0)
check('the cycles\' branches are kept: the one that was kept and the one that was left behind',
      gitx.rev(p.plugins, 'refs/heads/run-1_cycle-1') == c2 and gitx.rev(p.plugins, 'refs/heads/run-1_cycle-2') == c3
      and (git('rev-parse', f'{c3}^') == cO if c3 else False) and not gitx.branch_exists(p.plugins, 'run-1_cycle-3'))
refused = (read_json(EVO / 'step-3/step.json') or {}).get('phases', {}).get('propose', {}).get('result', {})
ref_txt = text(EVO / 'step-3/proposer/engine/refused-1.txt')
check('what a refused commit was is noted beside its reasons', ref_txt.startswith('commit ') and 'calc/assets-key.txt' in ref_txt, ref_txt[:300])
sha = ref_txt.split('\n')[0].split(' ')[-1] if ref_txt else 'none'
check('nothing of a refused commit stays in the repository', len(sha) == 40 and subprocess.run(
    ['git', '-C', str(p.plugins), 'cat-file', '-e', sha], capture_output=True).returncode != 0
    and not git('for-each-ref', 'refs/refused', 'refs/ae-fetch', 'refs/ae-view'), sha)
check('every step is one commit, and so is the outer proposer\'s', all(gitx.count(p.plugins, a, b) == 1 for a, b in (
    (c0, s1.get('commit_after')), (s1.get('commit_after'), c2), (c2, cO), (cO, c3))) if c3 and cO else False)
check('the repository\'s working tree is the last branch (run-7\'s), clean',
      git('rev-parse', '--abbrev-ref', 'HEAD') == 'run-7_cycle-2' and git('rev-parse', 'HEAD') == gitx.rev(p.plugins, 'refs/heads/run-7_cycle-2')
      and gitx.rev(p.plugins, 'refs/heads/run-6_cycle-1') == cO and not gitx.dirty(p.plugins),
      (git('rev-parse', '--abbrev-ref', 'HEAD'), git('status', '--short')[:300]))
files2 = set(git('ls-tree', '-r', '--name-only', cO).split('\n')) if cO else set()
check('step-1\'s plugin is in the frontier', {'wordstats/index.js', 'wordstats/skills/count-words/SKILL.md', 'wordstats/back/echo/service-image.tar.zst',
                                            'wordstats/evolutions/run-1/step-1/proposer.md'} <= files2)
check('what the proposer left uncommitted is not', 'wordstats/assets/left.txt' not in files2)
check('the removed plugin is a tombstone', sorted(f for f in files2 if f.startswith('ghost/')) == ['ghost/evolutions/run-1/step-2/proposer.md'],
      sorted(f for f in files2 if f.startswith('ghost/')))
S = aerules.PROPOSER_BUNDLE
strategy = gitx.show(p.plugins, cO, f'{S}/prompts/10-how-to-evolve.md') if cO else ''
check('the strategy changed, by the outer proposer alone: its rule is in the frontier, what its gate refused is not',
      'ET-OUTER-STRATEGY' in strategy and 'task_val_v-plugins' not in strategy and engine_test_scripts.SOURCE not in strategy
      and 'ET-OUTER-STRATEGY' not in gitx.show(p.plugins, c2, f'{S}/prompts/10-how-to-evolve.md')
      and [x for x in git('diff', '--name-only', c2, cO).split('\n')] == [f'{S}/evolutions/run-1/cycle-1/outer.md', f'{S}/prompts/10-how-to-evolve.md'],
      git('diff', '--name-only', c2, cO) if cO else '')
orec, why = aerules.read_record(gitx.show(p.plugins, cO, f'{S}/evolutions/run-1/cycle-1/outer.md')) if cO else (None, 'no commit')
check('the outer proposer\'s record has its header', why is None and orec['modified plugins'] == ['bundle-evolve-proposer']
      and orec['commit_before'] == c2 and str(orec['proposer session id']).startswith('session-'), why or orec)
check('no step proposer changed the strategy: it is the same from the start to the end of a cycle', all(
    git('rev-parse', f'{a}:{S}') == git('rev-parse', f'{b}:{S}') for a, b in ((c0, c2), (cO, c3))) if c3 and cO else False)
rec, why = aerules.read_record(gitx.show(p.plugins, cO, 'wordstats/evolutions/run-1/step-1/proposer.md')) if cO else (None, 'no commit')
check('an evolution record has its header, and names the commit of the repository (the step proposer wrote its view\'s)',
      why is None and rec['modified plugins'] == ['wordstats'] and rec['commit_before'] == c0
      and str(rec['proposer session id']).startswith('session-'), why or rec)
rec3, why3 = aerules.read_record(gitx.show(p.plugins, c3, 'dataset-constants/evolutions/run-1/step-3/proposer.md')) if c3 else (None, 'no commit')
check('so does the record of a step of the second cycle, which began at the outer proposer\'s commit',
      why3 is None and rec3['commit_before'] == cO, why3 or rec3)
skill, why = aerules.read_skill(p.plugins / 'wordstats/skills/count-words/SKILL.md')
check('a skill written by write_skill loads (a description with `: `)', why is None and ': ' in skill['description'], why)
blobs2 = gitx.blob_links(p.plugins, cO) if cO else set()
check('the proposer\'s new blob is in the store', len(blobs2) == 3 and all((p.blobs / b).exists() for b in blobs2), blobs2)
blobs3 = gitx.blob_links(p.plugins, c3) if c3 else set()
check('a changed data file is a new blob; the old one stays', len(blobs3 - blobs2) == 1 and all((p.blobs / b).exists() for b in blobs2 | blobs3))
check('the gate\'s reasons are told to the second proposer', all(x in text(EVO / 'step-3/proposer/engine/error-1.txt') for x in (
    'calc: changed without its evolution record', 'textkit: changed without its evolution record', 'raw resource `demo-api-key`')),
      text(EVO / 'step-3/proposer/engine/error-1.txt')[:500])
import hashlib  # noqa: E402
junk = hashlib.sha256(engine_test_scripts.JUNK.encode()).hexdigest() + '.txt'
store = {f.name for f in p.blobs.iterdir()}
linked = gitx.all_blob_links(p.plugins)
check('the gate took the refused commit\'s blob into the store, and it left with the phase',
      'blobs: 1 that the step brought in and no commit links to removed from the store' in log['run-1.6']
      and junk[:12] in log['run-1.6'] and junk not in store, sorted(store))
orphan = hashlib.sha256(b'engine test: an orphan\n').hexdigest()
check('what the engine did not bring into the store, it leaves there (the store may be shared)',
      {f'{orphan}.txt', f'.{orphan}.bin.tmp'} <= store and '] blobs: ' not in log['run-1.7'],
      (sorted(store), [ln for ln in log['run-1.7'].splitlines() if '] blobs: ' in ln]))
check('but for that, the blob store holds what the repository\'s commits link to', store - {f'{orphan}.txt', f'.{orphan}.bin.tmp'} == linked
      and len(linked) >= 4, (sorted(store), sorted(linked)))
st3 = read_json(EVO / 'step-3/step.json') or {}
check('a step writes down the blobs it brings in', junk in (st3.get('blobs_taken') or []) and len(st3.get('blobs_taken') or []) == 2, st3.get('blobs_taken'))
check('no key is in the repository, and nothing of a step proposer\'s view', engine_test_scripts.KEY not in git('log', '-p', '--all')
      and subprocess.run(['grep', '-rqa', engine_test_scripts.KEY, str(p.plugins / '.git')]).returncode != 0
      and not git('fsck', '--unreachable', '--no-reflogs', '--no-progress'), git('fsck', '--unreachable', '--no-reflogs', '--no-progress')[:300])
check('the proposer\'s clone is gone once its commit is in', not (EVO / 'step-1/proposer/workdir').exists()
      and not (EVO / 'step-3/proposer/workdir').exists() and not (VAL / 'cycle-1/outer/workdir').exists())
check('a proposer that left nothing leaves its clone to be read', (EVO / 'step-4/proposer/workdir/.git').is_dir())

# ------------------------------------------------------------------------------------------- raw resources
idx = {e['id']: e for e in rawres.index(p.raw)}
d = p.raw / 'demo-big-source/get_1'
check('the request is made at once: its directory, its script, index.json', idx.get('demo-big-source') == {
    'id': 'demo-big-source', 'status': '不可用', 'get_idx': None, 'note': 'human 正在找'} and (d / 'files').is_dir() and (d / 'fetch-demo-source.sh').is_file()
    and 'The demo source, whole' in text(d / 'request_human.md') and 'get_1/fetch-demo-source.sh' in text(d / 'request_human.md'), idx.get('demo-big-source'))
check('a request the engine cannot make is refused, and made nowhere', sorted(idx) == [
    'demo-api-key', 'demo-big-source', 'demo-judge-key', 'demo-table', 'pending-thing'] and not (p.raw / 'Bad Id').exists(), sorted(idx))
t2 = session_text(EVO / 'step-2/proposer', 0)
check('a resource has one open request: asking again makes nothing', '`demo-big-source` is asked for already (asked in run-1/step-1) and the person is on it' in t2
      and not (p.raw / 'demo-big-source/get_2').exists() and log['run-1.3'].count('the proposer asks for the raw resource `demo-big-source`') == 1, t2[-1500:])
check('what the person could not get is not asked for again, and the proposer reads why', '`pending-thing` was asked for and is not coming' in t2
      and '可以换 demo-table' in t2 and not (p.raw / 'pending-thing/get_2').exists(), idx.get('pending-thing'))
check('an update of a usable resource leaves it in use while the person works', idx.get('demo-table') == {
    'id': 'demo-table', 'status': '可用', 'get_idx': 1, 'note': 'human 正在找'} and 'stays 可用 with its current files' in t2
    and 'stay in use until you set `get_idx` to `2`' in text(p.raw / 'demo-table/get_2/request_human.md')
    and s2['proposer'].get('requests') == [{'id': 'demo-table', 'get': 2}], (idx.get('demo-table'), s2.get('proposer')))
ck = text(p.raw / 'demo-table/get_1/files_checksum')
check('the engine writes the files_checksum of a get that has none', 'raw resource demo-table: writing get_1/files_checksum' in log['run-1.1']
      and ck.endswith('  constants.csv\n') and len(ck.split('  ')[0]) == 64 and 'files_checksum' not in log['run-1.2'], ck[:200])
check('the person is told (in the log; no webhook in a test)', 'the proposer asks for the raw resource `demo-big-source`' in log['run-1.3'])
t1 = session_text(EVO / 'step-1/proposer', 1)
check('the proposer is told what came of its requests', 'raw_resources/demo-big-source/get_1/request_human.md is written' in t1
      and 'the request was not made' in t1)

# ------------------------------------------------------------------------------------------- a task session's view
pr = probes(EVO / 'step-4/task-1/workdir/probes.tsv')
check('the task session probed its view', len(pr) > 25, len(pr))


def ok(name: str) -> bool:
    return pr.get(name, ('', ''))[0] == 'ok'


def out(name: str) -> str:
    return pr.get(name, ('', ''))[1]


check('it is its own user: the step\'s first task is done by task-1', out('whoami') == 'task-1', out('whoami'))
check('its root holds what it may have and nothing else', out('ls_root').split() == [
    'bin', 'dev', 'etc', 'home', 'lib', 'lib32', 'lib64', 'libx32', 'opt', 'plugins', 'proc', 'root', 'run', 'runs-data', 'sbin',
    'static-plugins', 'sys', 'task', 'tmp', 'usr', 'var'], out('ls_root'))
check('its task is at /task, without its verify/', out('ls_task').split() == ['TASK.md'] and not ok('ls_verify') and not ok('ls_tasks'))
check('it sees its own step directory only', '/task-2' not in out('ls_runs_data') and 'evaluate' not in out('ls_runs_data')
      and out('ls_runs_data').count('/workdir') == 1, out('ls_runs_data'))
check('it sees no raw resources, no history, no engine state', not ok('ls_raw') and not ok('plugins_git') and not ok('plugins_evolutions')
      and not ok('engine_state'))
check('it sees nothing of the step proposers\' strategy, and no models file', not ok('proposer_bundle') and not ok('strategy')
      and ok('models_file') and out('models_file') == '', (out('proposer_bundle'), out('strategy'), out('models_file')))
check('the plugins and its task are read-only', not ok('write_plugins') and not ok('write_task'))
check('gated programs: what its task allows, and no other', ok('curl') and not ok('wget') and not ok('git') and not ok('pip') and not ok('docker'),
      {k: pr.get(k, ('?',))[0] for k in ('curl', 'wget', 'git', 'pip', 'docker')})
check('no key in its environment or in a command line', out('env_keys').strip() == '' and out('key_in_cmdline').strip() == '0',
      (out('env_keys'), out('key_in_cmdline')))
check('the session itself has its model\'s key and no other', out('session_keys').split() == ['AE_SCRIPTED_API_KEY'], out('session_keys'))
check('it sees its own processes only', ok('pids') and int(out('pids') or 99) < 30, out('pids'))
check('it logs into a plugin service as its service user, on its own files', ok('ssh_calc') and out('ssh_calc').startswith('service-task-')
      and 'via-ssh.txt' in out('ssh_calc') and text(EVO / 'step-4/task-1/workdir/via-ssh.txt').strip() == 'from-service', out('ssh_calc'))
check('in a service, another session\'s directory is closed to it', 'Permission denied' in out('ssh_other_dirs') or out('ssh_other_dirs').count('workdir') == 1,
      out('ssh_other_dirs'))
check('from a service\'s shell it does not get out of the cluster', not ok('ssh_net'), out('ssh_net')[-200:])
check('a service sees its own plugin, not the others', out('ssh_plugins').split()[:2] == ['blobs', 'calc'], out('ssh_plugins'))
check('a service uses the key the engine mounted', out('keyed').startswith('fingerprint ') and len(out('keyed')) == 24, out('keyed'))
check('a session logged into that service does not read the key', not ok('ssh_keyed_key') and engine_test_scripts.KEY not in out('ssh_keyed_key'), out('ssh_keyed_key'))
sp = system_prompt(EVO / 'step-4/task-1')
check('its prompt: the line it opens with, the fixed part, and nothing that evolves after it',
      'You are an agent that carries out one task in the environment described below.' in sp and 'You are `task-' in sp
      and '# How to work' not in sp and 'ET-OUTER-STRATEGY' not in sp and sp.rstrip().endswith(sp.split('# How it ends')[-1].rstrip()), sp[-300:])
check('its prompt: the task\'s text is not pasted in', 'engine-test task:' not in sp and '/task/TASK.md' in sp)
check('its prompt says nothing of the proposer or of evaluation', all(w not in sp.lower().replace('evolve-steps', '') for w in ('proposer', 'evaluat', 'checkpoint')),
      [w for w in ('proposer', 'evaluat', 'checkpoint') if w in sp.lower().replace('evolve-steps', '')])
check('a task session\'s prompt is the same before and after the plugins changed, but for its paths and services', system_prompt(
    EVO / 'step-1/task-1').split('# What you can use')[0].replace('step-1', 'X') == system_prompt(EVO / 'step-2/task-1').split('# What you can use')[0].replace('step-2', 'X'))
rv = text(EVO / 'step-4/task-1/verify_last/root-view.txt')
check('verify_last is root in a view of this task alone', 'id=root' in rv and 'pwd=/verify' in rv and 'No such file' in rv.split('ls_tasks=')[1].split('\n')[0]
      and '/task-2' not in rv and 'events=' in rv and 'events=0' not in rv, rv[:500])
shop = read_json(EVO / 'step-4/task-2/verify_last/result.json') or {}
check('a task\'s own service: reached by the session, its /out read by verify_last', shop.get('score') == 1 and shop.get('calls') == 2, shop)
check('verify_last reaches the task\'s service as root', text(EVO / 'step-4/task-2/verify_last/ssh-shop.txt').split() == ['root', '2'],
      text(EVO / 'step-4/task-2/verify_last/ssh-shop.txt'))
check('a task\'s MCP tools come through static_ae-session', 'mcp__shop__price' in session_text(EVO / 'step-4/task-2'))

# ------------------------------------------------------------------------------------------- the step proposer's view
pp = probes(EVO / 'step-1/proposer/requests/notes/probes.tsv')
pok = lambda n: pp.get(n, ('', ''))[0] == 'ok'          # noqa: E731
pout = lambda n: pp.get(n, ('', ''))[1]                  # noqa: E731
HEX = re.compile(r'^[0-9a-f]{40}$')
check('the proposer probed its view', len(pp) > 30, len(pp))
v0 = (pout('base').split() or [''])[0]
check('it is on its cycle\'s branch, at a checkpoint that has a name of its own in its view',
      pout('branch') == 'run-1_cycle-1' and len(pout('base').split()) == 2 and len(set(pout('base').split())) == 1 and bool(HEX.match(v0))
      and v0 != c0, pout('base'))
check('its view of the plugins begins where its cycle began: one commit, no other branch, nothing before',
      pout('git_log') == f'{v0} the checkpoint this batch started from;' and pout('plugins_git') == pout('git_log')
      and all(x not in pout('git_branches') for x in ('frontier', 'run-0')) and 'run-1_cycle-1' in pout('git_branches'),
      (pout('git_log'), pout('git_branches')))
check('it sees nothing of the evaluate tasks and steps, nor of the validate tasks and the validations',
      not pok('evaluate_tasks') and not pok('evaluate_steps') and not pok('validate_tasks') and not pok('validate_steps')
      and pout('ls_tasks').split() == ['evolve-tasks'], pout('ls_tasks'))
check('of the evolve steps it sees its own cycle\'s, and their history', pout('ls_runs_data').split() == [
    'evolve-steps', 'history.json', 'history.md', 'run-1', 'step-1'] and pout('history_steps').split() == ['run-1/step-1']
    and pout('history_words').strip() == '0', (pout('ls_runs_data'), pout('history_steps'), pout('history_words')))
check('the strategy is not in its plugins; it has the prompt files where its prompt reads them, and nothing else of it',
      not pok('bundles') and pok('strategy') and pout('strategy').split() == ['10-how-to-evolve.md', '20-how-to-build.md', 'prompts'],
      (pout('bundles'), pout('strategy')))
check('it reads every evolve task, its answers too', pok('evolve_tasks') and pout('verify_answers') == '13')
check('it reads the step\'s digest, the history and the sessions', pok('digest') and pok('history') and '## system' in pout('transcript')
      and '"steps": 4' in pout('transcript_facts'))
check('it reads a plugin\'s key; a model is no raw resource, and no models file is in its view', pout('plugin_key') == engine_test_scripts.KEY
      and 'No such file' in pout('model_resource') and pout('model_resource').strip().endswith('0') and pok('models_file')
      and pout('models_file') == '', (pout('model_resource'), pout('models_file')))
check('it sees every static plugin, its own (clinical-norms, deepseek-harness-docs) among them; clinical-norms says its library is not built here',
      all(n in pout('ls_static').split() for n in ('ae-session', 'clinical-norms', 'deepseek-harness-docs', 'scripted-llm'))
      and not pok('norms') and 'the library is not built here' in pout('norms'), (pout('ls_static'), pout('norms')))
check('it reads a plugin\'s large file at the checkpoint (its view\'s blobs/ is the store)',
      pok('plugins_blob') and '/blobs/' in pout('plugins_blob') and pout('plugins_blob').endswith('name,value'), pout('plugins_blob'))
root_own = ['bin', 'dev', 'etc', 'home', 'lib', 'lib32', 'lib64', 'libx32', 'opt', 'plugins', 'proc', 'raw_resources', 'root', 'run',
            'runs-data', 'sbin', 'static-plugins', 'sys', 'tasks', 'tmp', 'usr', 'var']
check('its root holds what it may have: nothing else', pout('ls_root').split() == root_own, pout('ls_root'))
check('the plugins, the raw resources and the tasks are read-only for it', not pok('write_plugins') and not pok('write_raw') and not pok('write_tasks'))
# (the way out of this host is slow and now and then drops a connection: the probe tries three times)
check('it reaches the network and has its own docker', pout('curl_out') == '200' and pok('docker'), (pout('curl_out'), pout('docker')))
check('it logs into a plugin service as service-proposer', pout('ssh_calc').startswith('service-proposer'), pout('ssh_calc'))
check('it does not see the engine\'s state', not pok('engine_state'))
check('what it runs sees no key: its model\'s is its session\'s alone', pok('env_keys') and pout('env_keys').strip() == ''
      and pout('session_keys').split() == ['AE_SCRIPTED_API_KEY'], (pout('env_keys'), pout('session_keys')))
tr = text(EVO / 'step-1/proposer/requests/notes/wordstats-try.txt')
check('ae-deploy runs its service as the cluster will', 'wordstats_echo\t127.0.0.2\tup' in tr and '== curl\nbuilt-by-the-proposer' in tr
      and 'service-proposer\nbuilt-by-the-proposer' in tr, tr[:400])
check('ae-try lists and calls a plugin\'s tools as a session would', 'count_words' in tr and 'count-words' in tr
      and '{"words":9,"most_frequent":"and"}' in tr and 'invalid arguments' in tr, tr[-700:])
cm = text(EVO / 'step-1/proposer/requests/notes/commit.txt')
check('ae-check --compose composes a task session\'s profile with its plugins', 'task profile `check-task` composes' in cm
      and 'proposer profile' not in cm, cm[:300])
early = text(EVO / 'step-1/proposer/requests/notes/check-before-record.txt')
check('ae-check names a changed plugin without its record', 'wordstats: changed without its evolution record' in early.split('== commit')[0])
check('the clone\'s hook refuses a commit the gate would not take', "refused: the engine's gate would not take this commit" in early
      and 'wordstats: changed without its evolution record' in early.split('== commit')[-1]
      and len(set(early.strip().split('\n')[-1].split()[1::2])) == 1, early[-700:])
bad = session_text(EVO / 'step-3/proposer', 0).split('### tool result')[-1]
check('the hook names a key in a commit; without the hook the gate refuses it', "refused: the engine's gate would not take this commit" in bad
      and 'raw resource `demo-api-key`' in bad.split('== without the hook')[0] and '== without the hook\nexit 0' in bad, bad[:900])
st2 = text(EVO / 'step-2/proposer/requests/notes/commit.txt')
check('bundles/ is not a step proposer\'s: ae-check refuses what it puts there', '`bundles/` is not yours to change' in st2.split('== ae-check')[0]
      and 'exit 1' in st2.split('== ae-check')[0] and st2.split('== ae-check')[1].split() [-2:] == ['exit', '0'] or 'exit 0\nexit 0' in st2, st2[:700])
check('the clone\'s hook refuses a second commit and allows an amend', 'refused: a step is one commit' in cm and '== amend\nexit 0' in cm, cm[-500:])
# what the second step of a cycle sees of the first: its commit, by the name the first step's proposer saw it by
view2 = text(EVO / 'step-2/proposer/requests/notes/view.txt').strip().split('\n')
own1 = re.search(r'== log\n([0-9a-f]{7,40}) ', cm)
check('the next step\'s proposer sees the commits of its cycle, by the names the proposers before it gave them',
      len(view2) == 4 and view2[1] == f'{v0} the checkpoint this batch started from' and view2[0].endswith('wordstats: a word counter, its skill and its echo service')
      and view2[2] == f'base {view2[0].split()[0]}' and bool(own1) and view2[0].startswith(own1[1])
      and view2[0].split()[0] != s1.get('commit_after'), view2)
check('in its view a record names the commit its proposer started from as that proposer saw it', view2[3:] == [f'commit_before: "{v0}"'], view2[3:])
psp = system_prompt(EVO / 'step-1/proposer', 0)
check('a task session\'s view has the static plugins installed for it, not the proposer\'s',
      ok('ls_static') and out('ls_static').split() == ['ae-session', 'scripted-llm'], out('ls_static'))
check('the proposer has the skill of the library of clinical norms; a task session does not',
      '`norms-to-skill`' in session_text(EVO / 'step-1/proposer') and '`norms-to-skill`' not in session_text(EVO / 'step-1/task-1'))
check('the proposer\'s prompt: its step, its tasks, the rules, its strategy', all(x in psp for x in (
    'You are the proposer of step `step-1` of run `run-1`', '- task-1: `task_arith_sum-csv`', '# What the engine requires of a plugin',
    '# How to get from a step to a change', '# How to build plugins', 'You are a coding agent powered by')), [x for x in (
        'You are the proposer of step', '- task-1: `task_arith_sum-csv`', '# What the engine requires', '# How to get from', '# How to build', 'You are a coding agent') if x not in psp])
check('the proposer\'s prompt: how often its batch is done, its step limit, the one rule, the history\'s table of the tasks', all(x in psp for x in (
    'The same batch is done 2 steps running.', 'You have 300 model steps', '# The one rule', f'the checkpoint you start from ({v0})',
    'for every task its reward in each step', '## Start from groups, not from tasks')), psp[:600])
check('the proposer\'s prompt says nothing of a validation, of an outer proposer, of another cycle or of a strategy to change', all(
    w not in psp.replace('run-1_cycle-1', '').lower() for w in ('validat', 'outer', 'cycle', 'frontier', 'evolve-proposer', 'et-outer-strategy')),
      [w for w in ('validat', 'outer', 'cycle', 'frontier', 'evolve-proposer') if w in psp.replace('run-1_cycle-1', '').lower()])
check('the second proposer is told of the first', 'A proposer of this step worked before you' in system_prompt(EVO / 'step-1/proposer', 1)
      and 'A proposer of this step worked before you' not in psp)
check('the proposer has its tools, and may start a session of its own', all(f'`{t}`' in psp for t in ('write_skill', 'write_evolution_record', 'request_raw_resource'))
      and '`subagent`' in tools_of(EVO / 'step-1/proposer') and '`web_search`' in tools_of(EVO / 'step-1/proposer'),
      tools_of(EVO / 'step-1/proposer')[:500])
# ---- the first step of the second cycle: nothing of the first cycle, of its validation or of the outer proposer
p3 = probes(EVO / 'step-3/proposer/requests/notes/probes.tsv')
o3 = lambda n: p3.get(n, ('', ''))[1]                    # noqa: E731
v3 = (o3('base').split() or [''])[0]
check('a step proposer of the second cycle: its view begins at that cycle, under a name that is not the repository\'s',
      o3('branch') == 'run-1_cycle-2' and o3('git_log') == f'{v3} the checkpoint this batch started from;' and v3 not in (c0, c2, cO, c3, v0)
      and bool(HEX.match(v3)), (o3('branch'), o3('git_log')))
check('it sees nothing of the first cycle: not its steps, not its records, not the plugin that was removed in it',
      o3('ls_runs_data').split() == ['evolve-steps', 'history.json', 'history.md', 'run-1', 'step-3'] and o3('history_steps').split() == ['run-1/step-3']
      and o3('records').strip() == '' and o3('history_words').strip() == '0', (o3('ls_runs_data'), o3('history_steps'), o3('records')))
check('nor of the validations and the outer proposer; the strategy it has is the one the outer proposer left',
      p3.get('validate_tasks', ('',))[0] == 'fail' and p3.get('validate_steps', ('',))[0] == 'fail' and p3.get('bundles', ('',))[0] == 'fail'
      and 'ET-OUTER-STRATEGY' in text(EVO / 'step-3/proposer/strategy/evolve-proposer/prompts/10-how-to-evolve.md')
      and 'ET-OUTER-STRATEGY' not in text(EVO / 'step-1/proposer/strategy/evolve-proposer/prompts/10-how-to-evolve.md'))
psp3 = system_prompt(EVO / 'step-3/proposer', 0)
check('the outer proposer\'s rule is in its prompt, rendered, and was not in the prompt of a step proposer of the first cycle',
      '2 steps are 2 such changes' in psp3 and 'ET-OUTER-STRATEGY' in psp3 and 'ET-OUTER-STRATEGY' not in psp and '{{' not in psp3)
views = {j: subprocess.run(['git', '-c', 'safe.directory=*', '-C', str(EVO / f'step-{j}/proposer/view'), 'log', '--all', '-p', '--format=%H %s'],
                           capture_output=True, text=True).stdout for j in (3, 4)}
check('what a step proposer could read of the repository holds nothing of the outer proposer or of the first cycle',
      all(views[j] and all(x not in views[j] for x in ('ET-OUTER-STRATEGY', 'evolve-proposer', 'wordstats: a word counter', 'ghost removed',
                                                       'one change at a time', c0, c2, cO)) for j in (3, 4)),
      [ln for j in (3, 4) for ln in views[j].split('\n') if re.match(r'^[0-9a-f]{40} ', ln)])
check('the second step of that cycle sees the first step\'s commit and nothing before the cycle',
      [ln.split(' ', 1)[1] for ln in views[4].split('\n') if re.match(r'^[0-9a-f]{40} ', ln)] == [
          'the constants table, rebuilt', 'the checkpoint this batch started from'], views[4][:300])

# ------------------------------------------------------------------------------------------- the outer proposer's view
OUT = VAL / 'cycle-1/outer'
po = probes(OUT / 'dsh_home/engine-test/probes.tsv')
ook = lambda n: po.get(n, ('', ''))[0] == 'ok'          # noqa: E731
oout = lambda n: po.get(n, ('', ''))[1]                  # noqa: E731
check('the outer proposer probed its view', len(po) > 18, len(po))
check('it is the cluster user proposer, on the next cycle\'s branch, at the checkpoint that was kept: the repository\'s own',
      oout('whoami') == 'proposer' and oout('branch') == 'run-1_cycle-2' and oout('base').split() == [c2, c2, 'outer'], oout('base'))
check('its root holds what it may have: the evolve and the validate tasks and steps, no raw resources, nothing of an evaluation',
      oout('ls_root').split() == sorted([x for x in root_own if x != 'raw_resources'] + ([SHARED.parts[1]] if SHARED else []))
      and oout('ls_tasks').split() == ['evolve-tasks', 'validate-tasks'] and oout('ls_runs_data').split() == ['evolve-steps', 'validate-steps']
      and not ook('raw') and not ook('evaluate'), (oout('ls_root'), oout('ls_tasks'), oout('ls_runs_data')))
check('it reads the validate tasks, their answers too, every validation and its sessions', ook('validate_answers') and 'verify_last.sh' in oout('validate_answers')
      and oout('validation').startswith('# The validations so far') and oout('validation_rows').strip() == '8' and '## system' in oout('validate_session'),
      (oout('validate_answers'), oout('validation')[:80], oout('validation_rows')))
check('it reads every cycle\'s evolve steps and their history, and the step proposers\' sessions',
      int((oout('history').split() or ['0'])[0]) > 0 and oout('history').split()[1:] == ['run-1/step-1', 'run-1/step-2'] and ook('step_session'),
      (oout('history'), oout('step_session')[:100]))
check('it sees the repository itself: every branch, the strategy, the records',
      all(b in oout('git_branches').split() for b in ('frontier', 'run-0', 'run-1_cycle-1', 'run-1_cycle-2'))
      and oout('strategy').split() == ['10-how-to-evolve.md', '20-how-to-build.md']
      and all(r in oout('records').split() for r in ('./wordstats/evolutions/run-1/step-1/proposer.md', './ghost/evolutions/run-1/step-2/proposer.md')),
      (oout('git_branches'), oout('records')))
check('the plugins are read-only for it; what it runs sees no key; it has no docker and no models file',
      not ook('write_plugins') and ook('env_keys') and oout('env_keys').strip() == '' and not ook('docker') and ook('models_file')
      and oout('models_file') == '' and oout('session_keys').split() == ['AE_SCRIPTED_API_KEY'],
      (oout('env_keys'), oout('session_keys'), oout('docker')[:80], oout('models_file')))
osp = system_prompt(OUT, 0)
check('the outer proposer\'s prompt: its cycle, what the engine knows of it, the one rule, what a prompt file is', all(x in osp for x in (
    'You are a coding agent powered by', 'You are the outer proposer of cycle `1` of run `run-1`', 'one batch of tasks is done 2 steps running',
    'Cycle 1 of run-1 had the step(s) `step-1` (reward 1.0000; commit', 'B was kept: the next cycle goes on from what this one made.',
    f'the checkpoint the next cycle starts from ({c2})', '# The one rule', '# What a prompt file is', '`{{#name}}...{{/name}}`',
    '`bundles/evolve-proposer/evolutions/run-1/cycle-1/outer.md`', 'You have 300 model steps')), [x for x in (
        'You are the outer proposer of cycle `1`', 'Cycle 1 of run-1 had', 'B was kept', '# The one rule', '# What a prompt file is') if x not in osp])
otools = tools_of(OUT)
check('the outer proposer has its record tool alone, no web tool, and may start a session of its own',
      '`write_evolution_record`' in otools and all(f'`{x}`' not in otools for x in ('write_skill', 'request_raw_resource', 'web_search', 'web_fetch'))
      and '`subagent`' in otools, otools[:500])
plug = text(OUT / 'dsh_home/engine-test/plugin.txt')
check('a plugin is not the outer proposer\'s to change: ae-check says so', 'calc/README.md: not yours to change' in plug and 'exit 1' in plug, plug[:400])
obad = text(OUT / 'dsh_home/engine-test/bad-commit.txt')
check('the clone\'s hook refuses a commit that names a validation task and the kind of the validate tasks; it is made without the hook',
      "refused: the engine's gate would not take this commit" in obad and 'the strategy names validation task(s): task_val_v-plugins' in obad
      and 'the strategy repeats a passage of a validation task' in obad
      and 'names kind(s) of task (val)' in obad and '== without the hook\nexit 0' in obad, obad[:900])
bare = text(OUT / 'dsh_home/engine-test/bare-record.txt')
check('a record of the outer proposer that names no evolve step: ae-check refuses it',
      'modification 1 names no evolve step in its reasons & evidences' in bare and 'exit 1' in bare, bare[:600])
oerr = text(OUT / 'engine/error-1.txt')
check('the gate refuses it: the validation task, the kind of task, and where the tasks come from, which only the engine knows',
      all(x in oerr for x in ('the strategy names validation task(s): task_val_v-plugins', 'names kind(s) of task (val)',
                              'the strategy repeats a passage of a validation task',
                              f'the strategy names where tasks come from ({engine_test_scripts.SOURCE})')) and engine_test_scripts.SOURCE not in obad.split('== without the hook')[0],
      oerr[:700])
check('the second outer proposer is told why, and what was refused is noted beside its reasons',
      'An outer proposer of this cycle worked here before you' in session_text(OUT, 1) and 'names validation task(s)' in session_text(OUT, 1)
      and text(OUT / 'engine/refused-1.txt').startswith('commit ') and 'bundles/evolve-proposer/prompts/10-how-to-evolve.md' in text(OUT / 'engine/refused-1.txt'),
      text(OUT / 'engine/refused-1.txt')[:300])
ocm = text(OUT / 'dsh_home/engine-test/commit.txt')
check('its repair: ae-check renders the strategy\'s prompt files; one commit, amended; a second one is refused',
      'ae-check: the strategy, ok' in ocm and ocm.split('== amend')[0].rstrip().endswith('exit 0') and '== amend\nexit 0' in ocm
      and 'refused: a step is one commit' in ocm, ocm[:900])
ost = read_json(OUT / 'outer.json') or {}
check('what the outer proposer ended as is on disk', (ost.get('result') or {}).get('status') == 'committed' and ost['result'].get('commit') == cO
      and ost.get('ckpt') == c2 and ost.get('branch') == 'run-1_cycle-2', ost)
vmd = text(p.validate_steps / 'validation.md')
check('validation.md: every cycle, what was kept, each validate task\'s results a checkpoint',
      all(x in vmd for x in (f'- cycle 0: the start `{c0[:12]}`: all 62.5', f'- cycle 1 (`run-1_cycle-1`): A `{c0[:12]}`: all 62.5; B `{c2[:12]}`: all 100.0; **B is kept**',
                             '**A is kept**', '| task | cycle-0 | cycle-1 B | cycle-2 B |', '| `task_val_v-plugins` | 0.25 0.25 | 1 1 | 1 1 |',
                             '| `task_val_v-constant` | 1 1 | 1 1 | 0 0 |')), vmd[:900])

# ------------------------------------------------------------------------------------------- digest and history
dg = read_json(EVO / 'step-1/digest.json') or {}
check('the digest counts what the sessions did', [t['task_id'] for t in dg.get('tasks', [])] == ['task_arith_sum-csv', 'task_text_word-count']
      and dg['tasks'][0]['tools'].get('mcp__calc__sum_numbers') == 1 and dg['tasks'][1]['skills'] == {'text-statistics': 1}
      and dg['tasks'][0]['verify_last'].get('result', {}).get('score') == 1, dg.get('tasks', [{}])[0].get('tools'))
check('the digest says what was offered', 'text_stats' in dg.get('plugin_tools_offered', []) and 'ghost-skill' in dg.get('skills_available', {}),
      dg.get('plugin_tools_offered'))
h = read_json(p.evolve_steps / 'history.json') or {}
tree = {b['branch']: b for b in h.get('cycles', [])}
check('the outer proposer\'s history: the cycles and what became of them', tree.get('run-1_cycle-1', {}).get('state', '').startswith('kept')
      and tree.get('run-1_cycle-2', {}).get('state', '').startswith('dropped'), {k: v.get('state') for k, v in tree.items()})
hm = text(p.evolve_steps / 'history.md')
check('the history: use step by step, no evaluation numbers', 'mcp__calc__sum_numbers' in hm and 'text-statistics' in hm and 'mean_score' not in hm
      and 'compare_result' not in hm and 'step-c' not in hm, hm[-400:])
h2 = text(EVO / 'step-2/proposer/engine/history.md')
check('a step proposer\'s history: its own cycle\'s steps, each task\'s reward in each, and how many rose and fell',
      all(x in h2 for x in ('# The evolve steps this batch has had', '- `task_arith_sum-csv`: 1:13 1:13', '- `task_text_word-count`: 1 0.50',
                            '- from step-1 to step-2: 0 task(s) rose, 1 fell', '`run-1/step-2`: 2 task(s), reward 0.7500'))
      and 'cycle' not in h2.lower() and 'validat' not in h2.lower(), h2[:900])
d2 = text(EVO / 'step-2/digest.md')
check('the digest gives the step\'s reward as the mean of its tasks\', and each task\'s', 'The reward of the step: 0.7500, the mean' in d2
      and '1 of 2 task(s) have 1, 0 have 0, 1 are between' in d2 and '| task-2 | `task_text_word-count` | 0.5 |' in d2, d2[:700])
check('the proposer of a step whose batch was done before is told so, with the rewards',
      'These tasks were also the tasks of step-1' in system_prompt(EVO / 'step-2/proposer') and '1.00 in step-1, 0.75 in this step' in system_prompt(EVO / 'step-2/proposer')
      and 'were also the tasks of' not in system_prompt(EVO / 'step-3/proposer'))
check('a session\'s trajectory reads as text', '### tool call `mcp__calc__sum_numbers`' in session_text(EVO / 'step-1/task-1'))

# ------------------------------------------------------------------------------------------- phases, breakpoints
st4 = read_json(EVO / 'step-4/step.json') or {}
check('a step\'s phases are on disk', sorted(st4.get('phases', {})) == ['propose', 'tasks'] and st4['phases']['tasks']['results'][0]['task'] == 'task-1')
put = sorted((EVO / 'step-3/unfinished').iterdir()) if (EVO / 'step-3/unfinished').is_dir() else []
check('the killed attempt at step-3: its unfinished task is put aside in the step, and nothing else',
      [x.name.split('-', 1)[1] for x in put] == ['task-1'] and not list(EVO.glob('step-3.unfinished-*')),
      ([x.name for x in put], [d.name for d in EVO.glob('step-3*')]))
check('it was killed in the middle of that task\'s session', len(put) == 1 and not (put[0] / 'engine/meta.json').exists()
      and (put[0] / 'dsh_home/sessions').is_dir())
kept_before, kept_after = read_json(part('run-1.5', 'task-2-meta.json')) or {}, read_json(EVO / 'step-3/task-2/engine/meta.json') or {}
check('the task done before the kill is kept as it was: its session ran once', kept_before and kept_before == kept_after
      and len(aetranscript.sessions(EVO / 'step-3/task-2/dsh_home')) == 1
      and len(aetranscript.sessions(EVO / 'step-3/task-1/dsh_home')) == 1,
      (kept_before.get('started_at'), kept_after.get('started_at')))
check('step.json says what was kept and what was done again',
      [(r.get('kept'), r.get('again')) for r in (read_json(EVO / 'step-3/step.json') or {}).get('resumed') or []] == [(['task-2'], ['task-1'])],
      (read_json(EVO / 'step-3/step.json') or {}).get('resumed'))
dg3 = read_json(EVO / 'step-3/digest.json') or {}
check('the digest of a step that went on has every task', [t.get('task') for t in dg3.get('tasks') or []] == ['task-1', 'task-2']
      and all(t.get('environment_reward') == 1 for t in dg3.get('tasks') or []), [(t.get('task'), t.get('environment_reward')) for t in dg3.get('tasks') or []])
check('the propose phase done again: what the earlier one left is removed, not put aside', not (EVO / 'step-4/unfinished').exists()
      and 'step-4: step-4/proposer is removed' in log['run-1.7'] and (EVO / 'step-4/proposer/dsh_home').is_dir(),
      [d.name for d in (EVO / 'step-4').glob('*')])
check('step-4\'s tasks ran once', len(aetranscript.sessions(EVO / 'step-4/task-1/dsh_home')) == 1)

# ------------------------------------------------------------------------------------------- evaluation
rows = read_jsonl(p.evaluations)
by = {}
for r in rows:
    by.setdefault((r['ckpt'], r['task_id']), []).append(r)
tasks = ['task_arith_mean-csv', 'task_data_constant', 'task_limits_tiny', 'task_verify_broken', 'task_tools_no-shell', 'task_docker_info',
         'task_flaky_provider']
check('evaluations: one result a (checkpoint, task) from run-1', all(len([r for r in by.get((c, t), []) if r['run'] == 'run-1']) == 1
                                                                    for c in (c0, cO) for t in tasks)
      and not any(r['ckpt'] in (c2, c3) and r['run'] == 'run-1' for r in rows), {k: len(v) for k, v in by.items() if len(v) != 1})
check('evaluations: a session that ended on a provider failure is no result', not any(r['step'] == 'step-c1-4' for r in rows))
check('run-2: everything was there, no step ran', not list((p.evaluate_steps / 'run-2').glob('step-*'))
      and (read_json(p.evaluate_steps / 'run-2/run-2-record-evaluate.json') or {}).get('status') == 'done')
r2 = (read_json(p.evaluate_steps / 'run-2/run-2-record-evaluate.json') or {}).get('compares', [{}])[0]
check('run-2: the frontier is reported, not compared', 'compare_result' not in r2 and r2.get('report', {}).get(cO, {}).get('results') == 7, r2.get('report'))
check('run-2 has no evolve record', not (p.evolve_steps / 'run-2').exists())
check('run-3: the second repeat of the frontier', all(len(by.get((cO, t), [])) == 2 and sorted(r['repeat'] for r in by[(cO, t)]) == [1, 2] for t in tasks),
      {t: len(by.get((cO, t), [])) for t in tasks})
r3 = read_json(p.evaluate_steps / 'run-3/run-3-record-evaluate.json') or {}
s3steps = (r3.get('compares') or [{}])[0].get('steps', [])
check('run-3: steps of 3 tasks', [len(s['tasks']) for s in s3steps] == [3, 3, 1], [len(s['tasks']) for s in s3steps])
m3 = [read_json(d / 'engine/meta.json') or {} for d in sorted((p.evaluate_steps / 'run-3/step-c1-1').glob('task-*'))]
check('run-3: the i-th task is done by task-<i>, one at a time', [m.get('user') for m in m3] == ['task-1', 'task-2', 'task-3']
      and all(m3[i]['ended_at'] <= m3[i + 1]['started_at'] for i in range(len(m3) - 1)) and '3 tasks, 1 at a time' in log['run-3'],
      [(m.get('user'), m.get('started_at'), m.get('ended_at')) for m in m3])
check('run-3: the report counts both repeats', r3.get('compares', [{}])[0].get('report', {}).get(cO, {}).get('results') == 14)

E1 = EVA / 'step-c1-1'
lim = next((d for d in sorted(EVA.glob('step-c1-*/task-*')) if (read_json(d / 'engine/meta.json') or {}).get('task_id') == 'task_limits_tiny'), None)
check('the step limit stops a session', lim is not None and sorted(f.name for f in (lim / 'workdir').iterdir()) == ['one.txt']
      and (read_json(lim / 'engine/meta.json') or {}).get('steps') == 2, lim)
check('a session is told its step limit', 'You have 2 model steps' in system_prompt(lim) if lim else False)
brk = next((d for d in sorted(EVA.glob('step-c1-*/task-*')) if (read_json(d / 'engine/meta.json') or {}).get('task_id') == 'task_verify_broken'), None)
check('a verify_last that fails is recorded, and the run goes on', brk is not None and (read_json(brk / 'engine/meta.json') or {}).get('verify_exit_code') == 3
      and 'broken on purpose' in text(brk / 'engine/verify_last.log'))
ns = next((d for d in sorted(EVA.glob('step-c1-*/task-*')) if (read_json(d / 'engine/meta.json') or {}).get('task_id') == 'task_tools_no-shell'), None)
offered = aetranscript.facts(aetranscript.main_session(ns / 'dsh_home')['events'])['offered'] if ns else []
check('native tool groups: a task without a shell has none', 'bash' not in offered and 'write' in offered and 'web_search' not in offered, offered)
check('its prompt says so', 'You have no shell' in system_prompt(ns) if ns else False)
dk = next((d for d in sorted(EVA.glob('step-c1-*/task-*')) if (read_json(d / 'engine/meta.json') or {}).get('task_id') == 'task_docker_info'), None)
check('a task that allows docker has its own rootless docker', dk is not None and 'rootless' in text(dk / 'workdir/docker.txt'), text(dk / 'workdir/docker.txt') if dk else '')
fl = EVA / 'step-c1-4/task-1/engine/meta.json'
check('an infrastructure failure is recognized', str((read_json(fl) or {}).get('infra_error')).startswith('AUTH'), read_json(fl))
ep = system_prompt(E1 / 'task-1')
check('an evaluate session\'s prompt is an evolve session\'s, but for its paths', ep.replace('evaluate-steps/run-1/step-c1-1', 'X').replace(
    'task-1', 'T') == system_prompt(EVO / 'step-1/task-1').replace('evolve-steps/run-1/step-1', 'X').replace('task-1', 'T'))
vp = system_prompt(VAL / 'cycle-0/step-1/task-1')
check('so is a validation session\'s', bool(vp) and vp.split('# What you can use')[0].replace('validate-steps/run-1/cycle-0/step-1', 'X') == system_prompt(
    EVO / 'step-1/task-1').split('# What you can use')[0].replace('evolve-steps/run-1/step-1', 'X'))
check('the evaluate and the validate steps hold no proposer', not list(p.evaluate_steps.glob('run-*/step-*/proposer'))
      and not list(p.validate_steps.glob('run-*/cycle-*/step-*/proposer')))

# ------------------------------------------------------------------------------------------- a web session
person = read_json(part('run-4.person', 'json')) or {}
wd = p.evaluate_steps / 'run-4/step-c1-1/task-1'
wm = read_json(wd / 'engine/meta.json') or {}
check('a web session: the engine prints the address that opens it', re.search(
    r'a web session waits for a person at http://127\.0\.0\.1:390\d\d/\?token=\S+', log['run-4']), log['run-4'][-600:])
check('a web session: the address opens from the host, and only with its token', person.get('opened') == 200
      and person.get('without_token') == 401, text(part('run-4.person', 'json'))[:600])
check('a web session: the person talks to the session and it works', person.get('session') is True and person.get('said') is True
      and person.get('written') is True and text(wd / 'workdir/answer.txt') == 'from the person\n' and wm.get('steps', 0) >= 2, person)
check('a web session: /finish is there and ends it', 'finish' in (person.get('commands') or []) and person.get('finish') == 'success'
      and wm.get('exit_code') == 0, (person.get('commands'), person.get('finish'), wm.get('exit_code')))
check('a web session: it is a result like any other', wm.get('verify_exit_code') == 0 and not wm.get('infra_error')
      and (read_json(wd / 'verify_last/result.json') or {}).get('score') == 1, wm)
wp = text(wd / 'engine/task.runtime.patch.yml')
check('a web session: the profile and its tools (goal, workflow) are a person\'s', 'profile: web' in wp and 'tool-goal' not in wp, wp[:300])
wsp = system_prompt(wd)
check('a web session: its prompt says a person ends it', '`/finish`' in wsp and 'model steps' not in wsp, wsp[-400:])

# ------------------------------------------------------------------------------------------- a run the person stops
E5, V5 = p.evolve_steps / 'run-5', p.validate_steps / 'run-5'
r5 = read_json(E5 / 'run-5-record-evolve.json') or {}
v5 = {c['idx']: c for c in (read_json(V5 / 'run-5-record-validate.json') or {}).get('cycles') or []}
e5 = read_json(p.evaluate_steps / 'run-5/run-5-record-evaluate.json') or {}
st5 = r5.get('steps') or []
AB, CD = ['task_arith_sum-csv', 'task_text_word-count'], ['task_shell_whoami', 'task_shop_basket-total']
check('run-5: one cycle of one step on the first batch', [(s.get('cycle'), s.get('batch'), s.get('tasks'), s.get('reward')) for s in st5] == [(1, 1, AB, 1.0)]
      and r5.get('cycle_steps') == 1, [(s.get('cycle'), s.get('batch'), s.get('reward')) for s in st5])
check('run-5: the checkpoint it starts from was validated by another run: nothing is run for cycle 0',
      (v5.get('cycle-0') or {}).get('steps') == [] and (v5.get('cycle-0') or {}).get('scores') == {'all': 1.0}
      and 'has 2 result(s) for every validate task already' in log['run-5.1'] and not list(V5.glob('cycle-0/step-*')), v5.get('cycle-0'))
c51 = v5.get('cycle-1') or {}
check('run-5: its step changed nothing a task session sees: nothing is validated, where the cycle began is kept',
      c51.get('a') == c51.get('b') == cO and c51.get('kept') == 'A' and c51.get('steps') == []
      and 'its steps changed nothing a task session sees: nothing to validate' in log['run-5.1'], c51)
check('run-5: the person is told of both validations', told['run-5.1'] == [
    'engine-test run-5 cycle-0 validate：起点 engine test 100.0；继续跑', 'engine-test run-5 cycle-1 validate：留 A；相对起点 engine test +0.0；继续跑'], told['run-5.1'])
o5 = read_json(V5 / 'cycle-1/outer/outer.json') or {}
check('run-5: its outer proposer leaves the strategy as it is: no commit, and no second outer proposer',
      (c51.get('outer') or {}).get('status') == 'no commit' and c51['outer'].get('attempts') == 1 and (o5.get('result') or {}).get('status') == 'no commit'
      and len(aetranscript.sessions(V5 / 'cycle-1/outer/dsh_home')) == 1 and gitx.rev(p.plugins, 'refs/heads/run-5_cycle-2') == cO
      and c51.get('next') == cO and 'breakpoint cycle-1:outer' in log['run-5.1'], (c51.get('outer'), o5.get('result')))
check('run-5: --finish stop ends the run as it stands, without a compare', e5.get('status') == 'done' and e5.get('compares') == []
      and (e5.get('finish') or {}).get('how') == 'stop' and not list((p.evaluate_steps / 'run-5').glob('step-*'))
      and '--finish stop: the run ends as it stands, without a compare' in log['run-5.2'] and r5.get('status') == 'done', e5.get('finish'))
bt = {(b.get('run'), b.get('cycle')): b for b in h.get('batches') or []}
check('the history: for each cycle, what each task of its batch got in each of its steps, and how many rose and fell',
      (bt.get(('run-1', 1)) or {}).get('steps') == ['step-1', 'step-2'] and (bt.get(('run-1', 1)) or {}).get('tasks') == {
          'task_arith_sum-csv': ['1:13', '1:13'], 'task_text_word-count': ['1', '0.50']}
      and (bt.get(('run-1', 1)) or {}).get('moves') == [{'from': 'step-1', 'to': 'step-2', 'rose': 0, 'fell': 1}]
      and (bt.get(('run-1', 2)) or {}).get('tasks') == {'task_shell_whoami': ['1', '1'], 'task_shop_basket-total': ['1', '1']}
      and (bt.get(('run-5', 1)) or {}).get('steps') == ['step-1'] and 'run-1 cycle 1 (step-1 .. step-2):' in hm, bt.get(('run-1', 1)))
check('the history: what a task\'s verification said the session delivered follows its reward; a task whose verification '
      'says nothing has the reward alone', '- `task_arith_sum-csv`: 1:13 1:13' in hm and '- `task_text_word-count`: 1 0.50' in hm
      and 'it follows the reward after a colon' in hm, hm[:600])
check('the summary is the history\'s: the digest stays as it was (its overview has no column for it; result.json is '
      'shown as it is)', '| task | task id | reward | model steps | exit | tool errors | infra |' in text(EVO / 'step-1/digest.md')
      and all('summary' not in t for t in (read_json(EVO / 'step-1/digest.json') or {}).get('tasks', [{}]))
      and ((read_json(EVO / 'step-1/digest.json') or {}).get('tasks') or [{}])[0].get('verify_last', {}).get('result', {}).get('summary') == '13',
      ((read_json(EVO / 'step-1/digest.json') or {}).get('tasks') or [{}])[0].get('verify_last'))
check('a task without environment_reward counts as 0', (read_json(next(d for d in sorted(EVA.glob('step-c1-*/task-*')) if (
    read_json(d / 'engine/meta.json') or {}).get('task_id') == 'task_verify_broken') / 'engine/meta.json') or {}).get('environment_reward', 'x') is None)

# ------------------------------------------------------------------------------------------- the largest batch
E6 = p.evolve_steps / 'run-6'
r6 = read_json(E6 / 'run-6-record-evolve.json') or {}
s6 = (r6.get('steps') or [{}])[0]
bulk = engine_test_scripts.bulk_tasks(MAX_TASK_USERS)
check('run-6: a batch as large as the host\'s task users allow, 16 of its sessions at once',
      (r6.get('batch_size'), r6.get('concurrency')) == (MAX_TASK_USERS, 16) and s6.get('tasks') == bulk and s6.get('reward') == 1.0,
      (r6.get('batch_size'), r6.get('concurrency'), s6.get('reward'), len(s6.get('tasks') or [])))
m6 = [read_json(E6 / f'step-1/task-{i}/engine/meta.json') or {} for i in range(1, MAX_TASK_USERS + 1)]
bad6 = [(i, m.get('user'), m.get('task_id'), m.get('exit_code'), m.get('environment_reward')) for i, m in enumerate(m6, 1)
        if (m.get('user'), m.get('task_id'), m.get('exit_code'), m.get('environment_reward')) != (f'task-{i}', bulk[i - 1], 0, 1)]
check('run-6: the i-th task is done by task-<i>, and every session did its task', not bad6, bad6[:5])
spans = [(m.get('started_at') or '', m.get('ended_at') or '') for m in m6]
most6 = max((sum(1 for a, b in spans if a <= t < b) for t, _ in spans), default=0)
check('run-6: no more sessions at once than --concurrency, and more than one', 2 <= most6 <= 16, most6)
check('run-6: the cluster goes with the concurrency, not with the batch: 16 network slots and the proposer\'s holder',
      ': 16 network slot(s) (net-1 .. net-16) and the proposer\'s: 17 holder(s), 17 network(s);' in log['run-6.1'],
      [x for x in log['run-6.1'].split('\n') if 'network slot(s)' in x])
who6 = [(i, text(E6 / f'step-1/task-{i}/workdir/identity.txt').split()) for i in range(1, MAX_TASK_USERS + 1)]
bad_who = [(i, got) for i, got in who6 if got != [f'task-{i}', f'task-{i}', f'/home/task-{i}']]
check('run-6: in every session, its user, hostname and home are those of task-<i>', not bad_who, bad_who[:5])
by_slot: dict[str, list[tuple[str, str]]] = {}
for m in m6:
    by_slot.setdefault(m.get('slot') or '?', []).append((m.get('started_at') or '', m.get('ended_at') or ''))
overlap = [s for s, xs in by_slot.items() if any(b[0] < a[1] for a, b in zip(sorted(xs), sorted(xs)[1:]))]
check('run-6: the tasks take the 16 slots in turn, one task a slot at a time, every slot many times',
      sorted(by_slot) == sorted(f'net-{s}' for s in range(1, 17)) and not overlap and min(len(x) for x in by_slot.values()) > 1,
      ({s: len(x) for s, x in by_slot.items()}, overlap))
dm6 = text(E6 / 'step-1/digest.md')
check('run-6: the digest begins with an overview, a line a task', 0 <= dm6.find('## Overview') < dm6.find('## task-1:')
      and sum(1 for x in dm6.split('\n') if x.startswith('| task-')) == MAX_TASK_USERS
      and f'| task-{MAX_TASK_USERS} | `task_bulk_n-{MAX_TASK_USERS}` | 1 |' in dm6, dm6[:600])
e6 = read_json(p.evaluate_steps / 'run-6/run-6-record-evaluate.json') or {}
check('run-6: its proposer committed nothing; --finish now: what the last validation kept is the frontier itself, nothing is compared',
      s6.get('commit_after') == s6.get('commit_before') and (e6.get('compares') or [{}])[0].get('compare_result') == '='
      and (e6.get('compares') or [{}])[0].get('steps') == [] and {k: (e6.get('finish') or {}).get(k) for k in ('how', 'cycle')} == {'how': 'now', 'cycle': 0}
      and e6.get('status') == 'done' and 'breakpoint step-1:propose' in log['run-6.1'] and '--finish now' in log['run-6.2'], (s6, e6.get('finish')))


# ------------------------------------------------------------------------------------------- --redo to an earlier step
E7 = p.evolve_steps / 'run-7'
A, B, C, D = (read_json(part(f'run-7.{i}', 'state.json')) or {} for i in (1, 2, 3, 4))


def stand(state: dict) -> list[tuple]:
    return [(s['idx'], s['status']) for s in state.get('steps') or []]


def began(state: dict, step: str) -> list:
    return [v for k, v in sorted((state.get('tasks_began') or {}).items()) if k.startswith(step + '/')]


def gone(commit: str) -> bool:
    return bool(commit) and subprocess.run(['git', '-C', str(p.plugins), 'cat-file', '-e', commit], capture_output=True).returncode != 0


ca, cb = A.get('commits') or [], B.get('commits') or []
check('run-7 part 1: two steps with a commit each, then step-3\'s tasks', stand(A) == [('1', 'done'), ('2', 'done'), ('3', 'running')]
      and len(ca) == 2 and A.get('tip') == ca[-1] and 'breakpoint step-3:tasks' in log['run-7.1']
      and A.get('dirs') == ['step-1', 'step-1/proposer', 'step-2', 'step-2/proposer', 'step-3']
      and [(c['idx'], c.get('validate'), c.get('b')) for c in A.get('cycles') or []] == [('cycle-0', 'done', None), ('cycle-1', None, None)],
      (stand(A), A.get('dirs'), A.get('cycles')))
check('run-7 part 2: of two --redo the earlier step is the one, and the steps after it count no more',
      'step-1: its phase propose is done again; step-2 .. step-3 after it count no more' in log['run-7.2']
      and 'step-3: its phase tasks is done again' not in log['run-7.2'] and 'breakpoint step-2:tasks' in log['run-7.2'],
      [ln for ln in log['run-7.2'].splitlines() if 'done again' in ln or 'breakpoint' in ln])
check('run-7 part 2: the records hold step-1 and the step-2 that began anew', stand(B) == [('1', 'done'), ('2', 'running')], stand(B))
check('run-7 part 2: the directories of the undone steps are removed, and nothing is put aside',
      B.get('dirs') == ['step-1', 'step-1/proposer', 'step-2'] and 'step-1: step-1/proposer is removed' in log['run-7.2']
      and 'step-2: step-2 is removed' in log['run-7.2'] and 'step-3: step-3 is removed' in log['run-7.2'], B.get('dirs'))
check('run-7 part 2: step-1\'s tasks are not done again; its proposer is, and step-2\'s tasks are',
      began(A, 'step-1') == began(B, 'step-1') and len(began(B, 'step-1')) == 2 and 'step-1: goes on after its phase(s) tasks' in log['run-7.2']
      and len(began(B, 'step-2')) == 2 and not set(began(A, 'step-2')) & set(began(B, 'step-2')), (began(A, 'step-1'), began(B, 'step-1')))
check('run-7 part 2: the branch went back to where step-1 began, and step-1 has a new commit', len(cb) == 1 and cb[0] not in ca
      and B.get('tip') == cb[0] and B['steps'][0]['commit_before'] == A.get('frontier') == B.get('frontier')
      and f'run-7_cycle-1 is back at {str(A.get("frontier"))[:12]} (from {str(A.get("tip"))[:12]})' in log['run-7.2'], (ca, cb))
check('run-7: the commits of the undone steps are not in the repository', len(ca) == 2 and all(gone(c) for c in ca), ca)
r1 = (B.get('redos') or [{}])[0]
check('run-7 part 2: the evaluate record says what was undone', len(B.get('redos') or []) == 1 and r1.get('redo') == 'step-1:propose'
      and r1.get('given') == ['step-3:tasks', 'step-1:propose'] and r1.get('step', {}).get('commit_after') == (ca or [None])[0]
      and [(s['idx'], s['status']) for s in r1.get('undone_steps') or []] == [('2', 'done'), ('3', 'running')]
      and r1.get('tip_before') == A.get('tip') and r1.get('tip_after') == A.get('frontier'), r1)
check('run-7: the evolve record has no trace of a redo',
      all('redos' not in s.get('evolve_record_keys', ['redos']) for s in (A, B, C, D))
      and 'redo' not in text(E7 / 'run-7-record-evolve.json'), B.get('evolve_record_keys'))
check('run-7 part 2: the blobs that only the undone commits linked to left the store', len(r1.get('blobs_removed') or []) == 2
      and set(r1.get('blobs_removed') or []) <= set(A.get('blobs') or []) and not set(r1.get('blobs_removed') or ['x']) & set(B.get('blobs') or []),
      r1.get('blobs_removed'))
check('run-7 part 3: a step\'s tasks again: the step after it counts no more, and the step\'s directory is removed',
      'step-1: its phase tasks is done again, and what follows it; step-2 after it counts no more' in log['run-7.3']
      and 'breakpoint step-1:tasks' in log['run-7.3'] and stand(C) == [('1', 'running')] and C.get('dirs') == ['step-1'], (stand(C), C.get('dirs')))
check('run-7 part 3: step-1\'s tasks are done again', len(began(C, 'step-1')) == 2 and not set(began(B, 'step-1')) & set(began(C, 'step-1')),
      (began(B, 'step-1'), began(C, 'step-1')))
r2 = (C.get('redos') or [{}, {}])[-1]
check('run-7 part 3: the branch is back at the frontier; the commit and its blob are gone', C.get('commits') == [] and C.get('tip') == C.get('frontier')
      and len(cb) == 1 and gone(cb[0]) and len(C.get('redos') or []) == 2 and r2.get('redo') == 'step-1:tasks'
      and r2.get('step', {}).get('commit_after') == (cb or [None])[0] and [s['idx'] for s in r2.get('undone_steps') or []] == ['2']
      and len(r2.get('blobs_removed') or []) == 1 and set(r2.get('blobs_removed') or []) <= set(B.get('blobs') or [])
      and not set(r2.get('blobs_removed') or ['x']) & set(C.get('blobs') or []), r2)
r7 = read_json(E7 / 'run-7-record-evolve.json') or {}
e7 = read_json(p.evaluate_steps / 'run-7/run-7-record-evaluate.json') or {}
check('run-7 part 4: the run goes on through its cycle and a second one without a redo', stand(D) == [(str(j), 'done') for j in range(1, 7)]
      and len(D.get('commits') or []) == 2 and D.get('tables') == ['textkit/assets/redo-step-1.txt', 'textkit/assets/redo-step-2.txt']
      and D.get('redos') == C.get('redos') and 'done again' not in log['run-7.4'] and r7.get('status') == 'done', (stand(D), D.get('commits')))
d7 = next((c for c in D.get('cycles') or [] if c.get('idx') == 'cycle-1'), {})
check('run-7 part 4: its cycle is validated: its last checkpoint, with the two tables, is no better than where it began, which is kept',
      d7.get('idx') == 'cycle-1' and d7.get('validate') == 'done' and d7.get('kept') == 'A' and d7.get('a') == D.get('frontier')
      and d7.get('b') == D.get('tip') and sorted((r['task_id'], r['repeat']) for r in read_jsonl(p.validations) if r.get('run') == 'run-7') == [
          ('task_val_v-constant', 1), ('task_val_v-constant', 2), ('task_val_v-plugins', 1), ('task_val_v-plugins', 2)], d7)
check('run-7: every step that counts is one commit on the step before it, with its record',
      [s.get('commit_before') for s in D.get('steps') or []] == [D.get('frontier'), *(D.get('commits') or []), *[D.get('frontier')] * 3]
      and all((E7 / f'step-{j}/proposer').is_dir() for j in range(1, 7))
      and all(f'textkit/evolutions/run-7/step-{j}/proposer.md' in git('ls-tree', '-r', '--name-only', 'refs/heads/run-7_cycle-1') for j in (1, 2)),
      D.get('steps'))
removed7 = set(r1.get('blobs_removed') or []) | set(r2.get('blobs_removed') or [])
check('run-7: the blobs of the undone commits stay out of the store; those of the commits that count are in it',
      len(removed7) == 3 and not removed7 & {f.name for f in p.blobs.iterdir()}
      and gitx.blob_links(p.plugins, gitx.rev(p.plugins, 'refs/heads/run-7_cycle-1')) <= {f.name for f in p.blobs.iterdir()}, sorted(removed7))
v7 = {c.get('idx'): c for c in (read_json(p.validate_steps / 'run-7/run-7-record-validate.json') or {}).get('cycles') or []}
l7 = log['run-7.4']
order7 = [l7.find(x) for x in ('step-3 (cycle 1, its step 3 of 3)', 'cycle 1: the validation keeps A', 'cycle 1: the strategy stays as it is (no commit',
                               'step-4 (cycle 2, its step 1 of 3)', 'step-5 (cycle 2, its step 2 of 3)', 'step-6 (cycle 2, its step 3 of 3)',
                               'breakpoint cycle-2:validate')]
check('run-7: two cycles of three steps: three steps, the cycle\'s validation, its outer proposer, three more steps, the second cycle\'s validation',
      sorted(v7) == ['cycle-0', 'cycle-1', 'cycle-2'] and [s.get('cycle') for s in r7.get('steps') or []] == [1, 1, 1, 2, 2, 2]
      and all(x >= 0 for x in order7) and order7 == sorted(order7), (sorted(v7), [s.get('cycle') for s in r7.get('steps') or []], order7))
check('run-7: the records hold each cycle\'s A and B, which was kept, and what its outer proposer left',
      all(v7.get(k, {}).get('a') and v7.get(k, {}).get('b') and v7.get(k, {}).get('kept') == 'A' for k in ('cycle-1', 'cycle-2'))
      and (v7.get('cycle-1', {}).get('outer') or {}).get('status') == 'no commit' and v7.get('cycle-1', {}).get('next') == D.get('frontier')
      and v7.get('cycle-2', {}).get('a') == v7.get('cycle-2', {}).get('b') == D.get('frontier') and not v7.get('cycle-2', {}).get('steps')
      and not v7.get('cycle-2', {}).get('outer'), {k: {x: (str(v)[:12] if isinstance(v, str) else v) for x, v in c.items() if x in ('a', 'b', 'kept', 'next', 'outer', 'steps')} for k, c in v7.items()})
check('run-7: what its validation kept is the frontier itself: nothing is compared, the frontier stays, the run is done',
      (e7.get('compares') or [{}])[0].get('compare_result') == '=' and (e7.get('finish') or {}).get('how') == 'cycle'
      and (e7.get('finish') or {}).get('cycle') == 2
      and e7.get('status') == 'done' and p.frontier() == cO, ((e7.get('compares') or [{}])[0].get('compare_result'), e7.get('finish')))


def clock(line: str) -> int:
    """The seconds of the day of a line of a run's log ([ae HH:MM:SS] ...)."""
    h, m, s = (int(x) for x in line[4:12].split(':'))
    return h * 3600 + m * 60 + s


lines6 = [x for x in log['run-6.1'].split('\n') if x.startswith('[ae ')]
at6 = {key: next((clock(x) for x in lines6 if mark in x), None) for key, mark in (
    ('start', 'the large directories'), ('slots', 'network slot(s)'), ('tasks', 'step-1: '), ('down', 'tearing down'))}
end6 = (read_json(part('run-6.1', 'json')) or {}).get('ended')
took6 = {'cluster_up': (at6['tasks'] or 0) - (at6['start'] or 0), 'run': (at6['down'] or 0) - (at6['start'] or 0),
         'teardown': clock(f'[ae {end6}]') - (at6['down'] or 0) if end6 else None,
         'left_after': (read_json(part('run-6.1', 'json')) or {}).get('left')} if all(v is not None for v in at6.values()) else {}
print(f'run-6 ({MAX_TASK_USERS} tasks, 16 at once): {json.dumps(took6)} (seconds: from the run\'s start to its first task; '
      'to its teardown; the teardown with the check of what is left)')

# ------------------------------------------------------------------------------------------- one slot, one task after another
E8 = p.evaluate_steps / 'run-8'
m8 = {}
for d in sorted(E8.glob('step-c1-*/task-*')):
    m = read_json(d / 'engine/meta.json') or {}
    m8[m.get('task_id')] = (m, d)
(shop_m, shop_d), (after_m, after_d) = m8.get('task_lan_shop', ({}, E8)), m8.get('task_lan_after', ({}, E8))
check('run-8: both tasks on the one network slot, the second after the first, both done',
      shop_m.get('slot') == after_m.get('slot') == 'net-1' and (shop_m.get('ended_at') or 'z') <= (after_m.get('started_at') or '')
      and shop_m.get('environment_reward') == after_m.get('environment_reward') == 1,
      [(m.get('task_id'), m.get('slot'), m.get('started_at'), m.get('ended_at'), m.get('environment_reward')) for m in (shop_m, after_m)])
addr = (text(shop_d / 'workdir/shop-address.txt').split() or [''])[0]
lan = text(after_d / 'workdir/lan.txt').strip()
check('run-8: the first task reached its own service, on the slot\'s LAN', not shop_m.get('service_problems')
      and text(shop_d / 'workdir/shop-reach.txt').strip() not in ('', '000') and lan and addr == f'{lan.rsplit(".", 1)[0]}.3',
      (addr, lan, text(shop_d / 'workdir/shop-reach.txt'), str(shop_m.get('service_problems'))[:300]))
check('run-8: the second task finds nothing of it: not by its name, not at the address it had on the slot\'s LAN',
      'exit 0' not in text(after_d / 'workdir/shop-name.txt') and text(after_d / 'workdir/before-reach.txt').strip() == '000',
      (text(after_d / 'workdir/shop-name.txt'), text(after_d / 'workdir/before-reach.txt')))

# ------------------------------------------------------------------------------------------- what verify_last reads of the raw resources
E9 = p.evaluate_steps / 'run-9'
m9 = {}
for d in sorted(E9.glob('step-c1-*/task-*')):
    m = read_json(d / 'engine/meta.json') or {}
    m9[m.get('task_id')] = (m, d)
(wk_m, wk_d), (wo_m, wo_d) = m9.get('task_judge_with-key', ({}, E9)), m9.get('task_judge_without', ({}, E9))
wk = read_json(wk_d / 'verify_last/result.json') or {}
wo = read_json(wo_d / 'verify_last/result.json') or {}
check('run-9: the raw resource a task declares for its verification is in verify_last\'s box, read-only: the files of its '
      'current get at /raw_resources/<id>/, and no other resource', wk.get('key_read') == 1 and wk.get('read_only') == 1
      and wk.get('raw_resources') == 'demo-judge-key ' and wk.get('files') == 'README.md judge_key ' and wk_m.get('environment_reward') == 1, wk)
check('run-9: the session of that task has no raw resources in its view', wk.get('session') == 'unseen', wk)
check('run-9: a task that names a judge gets it in verify_last\'s environment: where it is served, the key, and the model '
      'and the effort its endpoint is asked with (the task names openai/judge-1,low; the endpoint serves it as another)',
      wk.get('judge') == {'provider': 'openai', 'base_url': 'http://judge.invalid/v1', 'model': 'judge-1-served', 'effort': 'high',
                          'key_sha256': hashlib.sha256(engine_test_scripts.JUDGE_MODEL_KEY.encode()).hexdigest()}, wk.get('judge'))
check('run-9: a task that names none has nothing of a judge there', wo.get('judge_variables') == 0, wo)
check('run-9: a task that declares none has no raw resources in its verify_last\'s box, nor in its session\'s view',
      wo.get('raw_resources_there') == 0 and wo.get('session') == 'unseen' and wo_m.get('environment_reward') == 1, wo)
holding = [str(x) for x in [*E9.rglob('*'), *p.task_dir('evaluate').glob('judge/*/**/*'), part('run-9', 'log')]
           if x.is_file() and (engine_test_scripts.JUDGE_KEY in text(x) or engine_test_scripts.JUDGE_MODEL_KEY in text(x))]
check('run-9: neither key is in a file of the run, of its log or of the tasks', not holding, holding[:5])

# ------------------------------------------------------------------------------------------- services of tasks
E10 = p.evaluate_steps / 'run-10'
m10 = [(read_json(d / 'engine/meta.json') or {}, d) for d in sorted(E10.glob('step-c1-*/task-*'))]
check('run-10: two tasks that started together, each with its own service from one image: both services ran',
      len(m10) == 2 and all(not m.get('service_problems') and not m.get('infra_error') and m.get('environment_reward') == 1
                            for m, _ in m10) and all(text(d / 'workdir/reach.txt').strip() == '200' for _, d in m10),
      [(m.get('task_id'), m.get('service_problems'), text(d / 'workdir/reach.txt')) for m, d in m10])
check('run-10: the two started together, and the image was loaded and layered once',
      len(m10) == 2 and abs(clock('[ae ' + m10[0][0].get('started_at', 'T00:00:00')[11:19] + ']')
                            - clock('[ae ' + m10[1][0].get('started_at', 'T99:00:00')[11:19] + ']')) <= 2
      and len(re.findall(r'service image ae/engine-test/task/twin:\S+ loaded', log['run-10'])) == 1,
      re.findall(r'.*task/twin.*', log['run-10'])[:4])
E11 = p.evaluate_steps / 'run-11'
m11 = [read_json(d / 'engine/meta.json') or {} for d in sorted(E11.glob('step-c1-*/task-*'))]
check('run-11: a task whose own service did not start had no session, three times, and is no result',
      len(m11) == 3 and all(str(m.get('infra_error', '')).startswith('TASK_SERVICE: broken did not start') and 'exit_code' not in m
                            for m in m11) and not any(r.get('task_id') == 'task_broken_service' for r in read_jsonl(p.evaluations)),
      [(m.get('infra_error'), m.get('exit_code')) for m in m11])
check('run-11: the run stops: its evaluations are still missing after three rounds',
      'still missing after 3 rounds' in log['run-11'] and (read_json(E11 / 'run-11-record-evaluate.json') or {}).get('status') == 'failed',
      log['run-11'][-600:])

# ------------------------------------------------------------------------------------------- a checkpoint given (--ckpt)
E12 = p.evaluate_steps / 'run-12'
r12, j12 = read_json(E12 / 'run-12-record-evaluate.json') or {}, read_json(E12 / 'run.json') or {}
k12 = (r12.get('compares') or [{}])[0]
check('run-12: --ckpt names the cycle that was left behind; the run keeps the commit it named',
      j12.get('ckpt') == 'run-1_cycle-2' and j12.get('ckpt_commit') == c3 and r12.get('ckpt') == c3 and k12.get('ckpt') == c3,
      (j12.get('ckpt'), j12.get('ckpt_commit'), r12.get('ckpt'), k12.get('ckpt')))
check('run-12: that checkpoint is evaluated and reported, nothing is compared, the frontier does not move',
      r12.get('status') == 'done' and 'compare_result' not in k12 and 'candidate' not in k12 and set(k12.get('report') or {}) == {c3}
      and k12.get('frontier_before') == k12.get('frontier_after') == r12.get('frontier_before') == r12.get('frontier_after') == cO
      and (E12 / 'reports' / f'c1-{c3[:12]}.json').is_file() and bool(k12.get('steps'))
      and all(st.get('commit') == c3 for st in k12.get('steps') or []) and p.frontier() == cO,
      {k: k12.get(k) for k in ('frontier_before', 'frontier_after', 'compare_result', 'steps')})
rows12 = [r for r in read_jsonl(p.evaluations) if r.get('run') == 'run-12']
check('run-12: its results are that checkpoint\'s two repeats of the two tasks',
      sorted((r['ckpt'], r['task_id'], r['repeat']) for r in rows12) == [(c3, 'task_arith_mean-csv', 1), (c3, 'task_arith_mean-csv', 2),
                                                                           (c3, 'task_data_constant', 1), (c3, 'task_data_constant', 2)],
      [(r['ckpt'][:7], r['task_id'], r['repeat']) for r in rows12])
const = {c: [(read_json(p.dir / r['dir'] / 'verify_last/result.json') or {}).get('environment_reward')
             for r in read_jsonl(p.evaluations) if r['ckpt'] == c and r['task_id'] == 'task_data_constant' and r.get('run') != 'run-13']
         for c in (cO, c3)}             # (run-13 evaluates c3 once more, with another model: its row is not run-12's)
check('run-12: its sessions saw that checkpoint\'s plugins: the constant read from its data gives its answer, not the frontier\'s',
      len(const[c3]) == 2 and const[c3][0] == const[c3][1] and bool(const[cO]) and const[cO][0] != const[c3][0], const)
check('run-12: the report counts the checkpoint\'s two repeats', (k12.get('report') or {}).get(c3, {}).get('results') == 4,
      (k12.get('report') or {}).get(c3))
check('run-12: its log says what is evaluated and that the frontier stays',
      f'c1: {c3[:12]} is evaluated (--ckpt; the frontier stays {cO[:12]})' in log['run-12'], log['run-12'][-600:])

# ------------------------------------------------------------------------------------------- another model (--model-effort-task)
OTHER = engine_test_scripts.OTHER_MODEL
E13 = p.evaluate_steps / 'run-13'
r13, j13 = read_json(E13 / 'run-13-record-evaluate.json') or {}, read_json(E13 / 'run.json') or {}
k13 = (r13.get('compares') or [{}])[0]
rows13 = [r for r in read_jsonl(p.evaluations) if r.get('run') == 'run-13']
check('run-13: the run and its records name the model of its task sessions',
      r13.get('status') == 'done' and r13.get('model_effort_task') == j13.get('model_effort_task') == OTHER and r13.get('ckpt') == c3,
      (r13.get('status'), r13.get('model_effort_task'), j13.get('model_effort_task')))
check('run-13: what the process\'s model left of the checkpoint is not this model\'s: both tasks are done, once, and their rows say the model',
      sorted((r['ckpt'], r['task_id'], r['repeat'], r.get('model')) for r in rows13)
      == [(c3, 'task_arith_mean-csv', 1, OTHER), (c3, 'task_data_constant', 1, OTHER)],
      [(r['ckpt'][:7], r['task_id'], r['repeat'], r.get('model')) for r in rows13])
check('run-13: no other row says a model, and run-12\'s rows are as they were',
      not any('model' in r for r in read_jsonl(p.evaluations) if r.get('run') != 'run-13') and len(rows12) == 4)
patches13 = [yaml.safe_load(text(d / 'engine/task.runtime.patch.yml')) or [] for d in sorted((E13 / 'step-c1-1').glob('task-*'))]
row13 = lambda rows, rid: next((x.get('config') or {} for x in rows if x.get('id') == rid), {})      # noqa: E731
check('run-13: its sessions are that model\'s: the model, its effort, its declaration and the key of its endpoint',
      len(patches13) == 2 and all(
          (row13(x, 'agent-default-model').get('model'), row13(x, 'agent-default-model').get('reasoningEffort'),
           row13(x, 'llm-deepseek').get('apiKeyEnv'), [m.get('id') for m in row13(x, 'llm-deepseek').get('models') or []])
          == ('other-flash', 'low', 'AE_SCRIPTED_OTHER_API_KEY', ['other-flash']) for x in patches13),
      [(row13(x, 'agent-default-model'), row13(x, 'llm-deepseek').get('apiKeyEnv')) for x in patches13])
check('run-13: both sessions ended and were verified', all(r.get('exit_code') == 0 and r.get('verify_exit_code') == 0 for r in rows13)
      and len(rows13) == 2, [(r.get('exit_code'), r.get('verify_exit_code')) for r in rows13])
rep13 = (k13.get('report') or {}).get(c3, {})
check('run-13: the report is told the model and counts its results alone (run-12\'s four are not among them)',
      rep13.get('model') == OTHER and rep13.get('results') == 2 and (k12.get('report') or {}).get(c3, {}).get('model') == '',
      rep13)
check('run-13: the frontier does not move', r13.get('frontier_before') == r13.get('frontier_after') == cO and p.frontier() == cO)

# ------------------------------------------------------------------------------------------- the host
check('no cluster user has a process left', subprocess.run(['pgrep', '-u', ','.join(str(2000 + i) for i in range(0, MAX_TASK_USERS + 1))],
                                                          capture_output=True).returncode != 0)
models_yml = p.reproduce / 'init/models.yml'
check('file modes: a session\'s work is readable afterwards, the models file is its owner\'s alone', os.access(EVO / 'step-4/task-1/workdir/whoami.txt', os.R_OK)
      and models_yml.stat().st_mode & 0o077 == 0)
with_key = subprocess.run(['grep', '-rlF', engine_test_scripts.MODEL_KEY, str(EVO), str(VAL), str(EVA), str(p.reproduce), str(p.plugins), str(p.raw)],
                          capture_output=True, text=True).stdout.split()
check('the model\'s key is in the models file and in no file of a run, of the plugins or of the raw resources', with_key == [str(models_yml)], with_key[:5])
with_key = subprocess.run(['grep', '-rlF', engine_test_scripts.OTHER_MODEL_KEY, str(EVO), str(VAL), str(EVA), str(p.reproduce), str(p.plugins), str(p.raw)],
                          capture_output=True, text=True).stdout.split()
check('so is the key of the model a run named for its task sessions', with_key == [str(models_yml)], with_key[:5])

print(f'{count - len(failed)}/{count} checks passed' + (f'; FAILED: {len(failed)}' if failed else ''))
sys.exit(1 if failed else 0)
