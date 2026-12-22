#!/usr/bin/python3
"""The engine's unit tests: its rules and its bookkeeping, without a cluster, docker or a model.

  /usr/bin/python3 engine/tests/unit_test.py [-v] [TestName ...]

They work in a temporary AE_ROOT and AE_STATE; nothing of the host's processes is touched.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix='ae-unit-'))
os.environ['AE_ROOT'] = str(TMP / 'root')
os.environ['AE_STATE'] = str(TMP / 'state')
os.environ['AE_NOTIFY_WEBHOOK'] = 'off'
os.environ.pop('AE_MODELS', None)       # the tests have a models file of their own (in their AE_ROOT)
ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ENGINE / 'runtime/lib'))

import yaml  # noqa: E402

import aerules  # noqa: E402
import aetranscript  # noqa: E402
from ae import digest, dshcfg, gate, gitx, models, notify, rawres, taskconf  # noqa: E402
from ae.process import Process, init_process, new_task, tree_hash, update_static  # noqa: E402
from ae.run import Breakpoint, Breaks, Run, RunArgs, batch, cycle_of, parse_break, parse_redo, validate_line  # noqa: E402
from ae.step import environment_reward, reward  # noqa: E402
from ae.util import AeError, kebab, mount_of, read_json, uid_of, write_json  # noqa: E402

SESSION = ENGINE / 'process_template/static-plugins/ae-session'
PKG = '{"name": "%s", "type": "module", "dsh": {"manifestVersion": 1, "bundle": {"patch": "./cordis.patch.yml"}}}\n'


def w(path: Path, text: str, mode: int | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if mode:
        path.chmod(mode)
    return path


def tree(root: Path) -> Path:
    """A minimal plugins tree the rules accept: the step proposers' strategy, and the blob store."""
    w(root / aerules.STRATEGY_PROMPTS / '10-how.md', '# How to work\n\nStep {{step}} of {{run}}.\n')
    (root / 'blobs').mkdir(parents=True, exist_ok=True)
    return root


def plugin(root: Path, name: str, skill: str | None = None) -> Path:
    d = root / name
    w(d / 'package.json', PKG % name)
    w(d / 'cordis.patch.yml', '[]\n')
    if skill:
        w(d / 'skills' / skill / 'SKILL.md', f'---\nname: {skill}\ndescription: "what it is for"\n---\n\nbody\n')
    return d


def raw_root(root: Path, entries: dict[str, dict | None]) -> Path:
    """A raw_resources directory: {id: {file: (text, mode)} | None (not usable)}."""
    index = []
    for rid, files in entries.items():
        if files is None:
            index.append({'id': rid, 'status': '不可用', 'get_idx': None})
            continue
        for name, (text, mode) in files.items():
            w(root / rid / 'get_1/files' / name, text, mode)
        index.append({'id': rid, 'status': '可用', 'get_idx': 1})
    w(root / 'index.json', json.dumps(index, ensure_ascii=False))
    return root


def models_yml(path: Path, endpoints: list[dict], mode: int = 0o600) -> Path:
    """A models.yml: the endpoints and their keys (ae/models.py)."""
    return w(path, yaml.safe_dump({'endpoints': endpoints}), mode)


# the models file of the tests' AE_ROOT: what a process's roles resolve against unless a test names its own (AE_MODELS)
models_yml(TMP / 'root' / 'models.yml', [{'id': 'x', 'provider': 'deepseek', 'api_key': 'key-of-the-tests-endpoint'}])


def record(ids: list[str], base: str, session: str = 'session-1') -> str:
    return (f'---\ntime: "2026-11-25T10:00:00Z"\nproposer session id: "{session}"\nmodified plugins: {json.dumps(ids)}\n'
            f'commit_before: "{base}"\n---\n# global summary\ns\n\n# local modifications\n## modification 1\n'
            '1. modification: m\n2. reasons & evidences: r\n')


def node(script: str, cwd: Path | None = None) -> str:
    p = subprocess.run(['node', '--input-type=module', '-e', script], capture_output=True, text=True, cwd=cwd)
    if p.returncode != 0:
        raise AssertionError(p.stderr[-3000:])
    return p.stdout


class Naming(unittest.TestCase):
    def test_kebab_and_users(self):
        self.assertEqual(kebab('seg-liver'), 'seg-liver')
        for bad in ('Seg', 'a_b', '-a', 'a--b', ''):
            with self.assertRaises(AeError):
                kebab(bad)
        self.assertEqual((uid_of('proposer'), uid_of('task-1'), uid_of('task-1024')), (2000, 2001, 3024))
        for bad in ('task-0', 'task-1025', 'root', 'task-x'):
            with self.assertRaises(AeError):
                uid_of(bad)

    def test_plugin_ids(self):
        self.assertEqual(aerules.plugin_id('pubmed'), 'pubmed')
        self.assertEqual(aerules.plugin_id('bundles/evolve-proposer'), 'bundle-evolve-proposer')
        self.assertEqual(aerules.rel_of('bundle-evolve-proposer'), 'bundles/evolve-proposer')
        self.assertEqual(aerules.rel_of('bundles/evolve-proposer/'), 'bundles/evolve-proposer')
        for bad in ('blobs', 'bundles', 'a/b/c'):
            with self.assertRaises(aerules.RuleError):
                aerules.plugin_id(bad)
        self.assertEqual(aerules.plugin_of('pubmed/skills/x/SKILL.md'), 'pubmed')
        self.assertEqual(aerules.plugin_of('bundles/evolve-proposer/prompts/a.md'), 'bundles/evolve-proposer')
        for outside in ('.gitignore', 'README.md', 'blobs/abc', 'bundles/x'):
            self.assertIsNone(aerules.plugin_of(outside))
        self.assertEqual(aerules.service_id('pubmed', 'api'), 'pubmed_api')


class Schedule(unittest.TestCase):
    def test_batches_are_full_and_go_round(self):
        self.assertEqual([batch(['a', 'b', 'c', 'd'], 2, k) for k in (1, 2, 3)], [['a', 'b'], ['c', 'd'], ['a', 'b']])
        self.assertEqual([batch(['a', 'b', 'c'], 2, k) for k in (1, 2, 3)], [['a', 'b'], ['c', 'a'], ['b', 'c']])
        self.assertEqual(batch(['a'], 3, 2), ['a', 'a', 'a'])
        tasks = [str(i) for i in range(1, 51)]                   # 50 tasks, 16 a batch
        self.assertEqual([(b[0], b[-1], len(b)) for b in (batch(tasks, 16, k) for k in range(1, 8))],
                         [('1', '16', 16), ('17', '32', 16), ('33', '48', 16), ('49', '14', 16), ('15', '30', 16), ('31', '46', 16),
                          ('47', '12', 16)])
        self.assertEqual(batch(tasks, 16, 4)[:3], ['49', '50', '1'])

    def test_cycles(self):
        """A cycle is cycle_steps steps on one batch: step j is of cycle (j - 1) // cycle_steps + 1."""
        self.assertEqual([cycle_of(j, 3) for j in range(1, 8)], [1, 1, 1, 2, 2, 2, 3])
        self.assertEqual([cycle_of(j, 1) for j in (1, 2, 3)], [1, 2, 3])

    def test_what_a_person_is_told_after_a_validation(self):
        start = {'mcq': 0.5, 'ehr': 0.8}
        self.assertEqual(validate_line('p', 'run-2', 0, None, {}, start), 'p run-2 cycle-0 validate：起点 mcq 50.0 / ehr 80.0；继续跑')
        self.assertEqual(validate_line('p', 'run-2', 3, 'B', start, {'mcq': 0.512, 'ehr': 0.75}),
                         'p run-2 cycle-3 validate：留 B；相对起点 mcq +1.2 / ehr -5.0；继续跑')
        self.assertEqual(validate_line('p', 'run-2', 1, 'A', start, {'mcq': 0.5, 'chat': 0.4}, {'mcq': 'MedXpertQA'}),
                         'p run-2 cycle-1 validate：留 A；相对起点 MedXpertQA +0.0 / chat ?；继续跑')

    def test_reward(self):
        d = TMP / 'reward'
        for i, text in enumerate(('{"environment_reward": 1}', '{"environment_reward": 0, "x": 2}', '{"score": 1}', 'not json',
                                  '{"environment_reward": 0.5}', '{"environment_reward": true}', '[1]')):
            w(d / str(i) / 'result.json', text)
        self.assertEqual([environment_reward(d / str(i)) for i in range(7)] + [environment_reward(d / 'none')],
                         [1, 0, None, None, 0.5, None, None, None])
        # a reward is a number from 0 to 1: 0 or 1 where a task is right or wrong, a share where it is scored
        for i, (text, want) in enumerate((('{"environment_reward": 0.123456}', 0.1235), ('{"environment_reward": 1.0}', 1),
                                          ('{"environment_reward": 0.0}', 0), ('{"environment_reward": 1.01}', None),
                                          ('{"environment_reward": -0.1}', None), ('{"environment_reward": "0.5"}', None),
                                          ('{"environment_reward": NaN}', None), ('{"environment_reward": null}', None))):
            w(d / f'f{i}' / 'result.json', text)
            self.assertEqual(environment_reward(d / f'f{i}'), want, text)
        self.assertIsInstance(environment_reward(d / 'f1'), int)
        # a step's reward is the mean of its tasks' rewards; a task without one counts as 0
        self.assertEqual(reward([{'environment_reward': 1}, {'environment_reward': 0}, {'environment_reward': None}, {}]), 0.25)
        self.assertEqual(reward([{'environment_reward': 1}, {'environment_reward': 0.5}, {'environment_reward': 0.25}, {}]), 0.4375)
        self.assertIsNone(reward([]))

    def test_summary(self):
        """What a verify_last says the session delivered: a string or a number, one line, 16 characters at most."""
        d = TMP / 'summary'
        cases = (('{"environment_reward": 0, "summary": "G"}', 'G'), ('{"summary": 3}', '3'), ('{"summary": 2.5}', '2.5'),
                 ('{"summary": "a\\nvery long summary text"}', 'a very long summ'), ('{"summary": "  B \\r\\n"}', 'B'),
                 ('{"summary": "fifteen chars  x"}', 'fifteen chars  x'), ('{"summary": "fifteen chars   y"}', 'fifteen chars'),
                 ('{"summary": ""}', None), ('{"summary": "  "}', None), ('{"summary": true}', None), ('{"summary": ["A"]}', None),
                 ('{"summary": {"a": 1}}', None), ('{"summary": null}', None), ('{"environment_reward": 1}', None),
                 ('["A"]', None), ('not json', None))
        for i, (text, _) in enumerate(cases):
            w(d / str(i) / 'result.json', text)
        self.assertEqual([digest.result_summary(d / str(i)) for i in range(len(cases))] + [digest.result_summary(d / 'none')],
                         [want for _, want in cases] + [None])

    def test_breakpoints(self):
        self.assertEqual(parse_break('step-3:tasks'), 'step-3:tasks')
        self.assertEqual(parse_break('step-3'), 'step-3:propose')
        self.assertEqual(parse_break('Cycle-2:Validate'), 'cycle-2:validate')
        self.assertEqual(parse_break('cycle-0:validate'), 'cycle-0:validate')
        self.assertEqual([parse_break(x) for x in ('tasks', 'propose', 'validate', 'outer')], ['tasks', 'propose', 'validate', 'outer'])
        for bad in ('step-0', 'step-1:merge', 'next', 'compare', 'compare-1', 'cycle-0:outer', 'cycle-1', 'cycle-01:outer', ''):
            with self.assertRaises(AeError):
                parse_break(bad)
        self.assertEqual(parse_redo('step-2:propose'), ('2', 'propose'))
        with self.assertRaises(AeError):
            parse_redo('step-2')
        b = Breaks(['step-1:tasks', 'propose', 'cycle-2:outer', 'validate'])
        with self.assertRaises(Breakpoint) as c:
            b.at('1', 'tasks')
        self.assertEqual(c.exception.where, 'step-1:tasks')
        b.at('2', 'tasks')                       # no breakpoint there
        with self.assertRaises(Breakpoint):
            b.at('7', 'propose')                 # `propose`: of every step
        b.at_cycle(1, 'outer')
        with self.assertRaises(Breakpoint) as c:
            b.at_cycle(2, 'outer')
        self.assertEqual(c.exception.where, 'cycle-2:outer')
        for k in (0, 5):
            with self.assertRaises(Breakpoint):
                b.at_cycle(k, 'validate')        # `validate`: of every cycle, the validation of the start too


class Slots(unittest.TestCase):
    """Who a session is and the network it is on are two things (r2's G1): the cluster has a network slot for each
    session that runs at once, and a step's i-th task is done by task-<i> on a slot that is free."""

    @staticmethod
    def step(slots: list[str], jobs: int, d: Path):
        import threading
        from types import SimpleNamespace
        from ae.step import Job, Step, TaskRef
        st = Step.__new__(Step)                     # (no process, no cluster: what is tested needs neither)
        st.s = SimpleNamespace(idx='1')
        st.c = SimpleNamespace(slots=lambda: list(slots))
        st.dir = d
        st.state = {'phases': {}}
        st.jobs = [Job(i=i, ref=TaskRef(f'task_a_t{i}', f'h{i}'), kind='evolve', root=d, dir=d / f'task-{i}', engine={})
                   for i in range(1, jobs + 1)]
        st._abort = threading.Event()
        return st

    def test_the_tasks_take_free_slots(self):
        import threading
        import time
        st = self.step(['net-1', 'net-2', 'net-3'], 10, TMP / 'slots-a')
        held, seen, lock = {}, [], threading.Lock()

        def task(job):
            with lock:
                if job.net in held:
                    raise AssertionError(f'{job.net} is held by task-{held[job.net]} and given to {job.name}')
                held[job.net] = job.i
                seen.append((job.i, job.user, job.net))
            time.sleep(0.03 * (job.i % 3 + 1))
            with lock:
                del held[job.net]
            return {'task': job.name, 'steps': 1, 'exit_code': 0}
        st._task = task
        out = st._run_tasks({2: {'task': 'task-2', 'kept': True}})
        self.assertEqual([r['task'] for r in out], [f'task-{i}' for i in range(1, 11)])
        self.assertTrue(out[1].get('kept'))                 # a task kept from an earlier attempt is not done again
        self.assertEqual(sorted(i for i, _, _ in seen), [1, 3, 4, 5, 6, 7, 8, 9, 10])
        self.assertTrue(all(user == f'task-{i}' for i, user, _ in seen))       # the i-th task: task-<i>, on any slot
        nets = [n for _, _, n in seen]
        self.assertEqual(set(nets), {'net-1', 'net-2', 'net-3'})
        self.assertTrue(any(nets.count(n) > 1 for n in nets))                   # a slot does one task after another

    def test_tasks_that_start_together_share_the_layering_of_an_image(self):
        """r2's G39: an image that several tasks need at once is loaded and layered once; the others take it then. A
        layering that fails says what docker says."""
        import subprocess as sp
        import threading
        import time
        from ae import images
        tar = w(TMP / 'images/svc.tar.zst', 'x')
        made, builds, lock = set(), [], threading.Lock()
        fail = {'say': None}

        def fake_run(cmd, check=True, timeout=None, **kw):
            if isinstance(cmd, str):                                    # zstd -dc < tar | docker load
                time.sleep(0.2)
                return sp.CompletedProcess(cmd, 0, 'Loaded image: base:1\n', '')
            if cmd[:3] == ['docker', 'image', 'inspect']:
                return sp.CompletedProcess(cmd, 0 if cmd[3] in made else 1, '', '')
            if cmd[:2] == ['docker', 'build']:
                tag = cmd[cmd.index('-t') + 1]
                time.sleep(0.3)
                with lock:
                    builds.append(tag)
                    if fail['say']:
                        return sp.CompletedProcess(cmd, 1, '', fail['say'])
                    if tag in made:
                        return sp.CompletedProcess(cmd, 1, '', f'failed to solve: image "{tag}": already exists')
                    made.add(tag)
                return sp.CompletedProcess(cmd, 0, 'sha256:1\n', '')
            raise AssertionError(cmd)
        saved = images.run, images._context
        images.run, images._context = fake_run, lambda kind, base, dest: Path(dest).mkdir(parents=True, exist_ok=True)
        try:
            got, errors = [], []

            def one():
                try:
                    got.append(images.ensure(tar, 'c0ffee', 'unit', 'task/ehr', 'task'))
                except AeError as e:
                    errors.append(str(e))
            ts = [threading.Thread(target=one) for _ in range(4)]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
            self.assertEqual(errors, [])
            self.assertEqual(len(set(got)), 1)
            self.assertEqual(len(got), 4)
            self.assertEqual(len(builds), 1)                            # layered once, the other three waited
            # a layering that fails: docker's own words, no guess at the cause
            fail['say'] = 'failed to solve: process "/bin/sh -c install" did not complete successfully: exit code 2'
            with self.assertRaises(AeError) as c:
                images.ensure(tar, 'beef', 'unit', 'task/ehr', 'task')
            self.assertIn('docker says: failed to solve: process', str(c.exception))
            self.assertNotIn('it needs /bin/sh', str(c.exception))
            # one that fails because another engine's process made the image meanwhile: the image is there
            fail['say'] = 'already exists'
            tag = images.tag_of('unit', 'task/ehr', 'cafe', 'task')
            orig = fake_run

            def racing(cmd, check=True, timeout=None, **kw):
                r = orig(cmd, check, timeout, **kw)
                if isinstance(cmd, list) and cmd[:2] == ['docker', 'build']:
                    made.add(tag)
                return r
            images.run = racing
            self.assertEqual(images.ensure(tar, 'cafe', 'unit', 'task/ehr', 'task'), tag)
        finally:
            images.run, images._context = saved

    def test_a_task_view_has_no_static_plugin_of_the_proposer(self):
        """r2's G44, D38: a task session's view has the static plugins installed for it, not the proposer's."""
        from types import SimpleNamespace
        d = TMP / 'task-view'
        st = self.step(['net-1'], 1, d)
        st.p = SimpleNamespace(runs=TMP, blobs=TMP / 'blobs')
        st.tree = TMP / 'tree'
        st.c = SimpleNamespace(static_dir=TMP / 'run-statics', statics={'ae-session': 'a', 'clinical-norms': 'b',
                                                                        'deepseek-harness-docs': 'c', 'scripted-llm': 'd'})
        job = st.jobs[0]
        got = [b[1] for b in st._task_binds(job) if b[1].startswith('/static-plugins')]
        self.assertEqual(got, ['/static-plugins/ae-session', '/static-plugins/scripted-llm'])

    def test_a_task_view_has_the_blob_store_only_where_the_plugins_link_a_blob(self):
        """r3's G64: a checkpoint whose plugins link to no blob (the empty library) is seen without /plugins/blobs; one
        whose plugins link to a blob is seen with the whole store there, as before."""
        from types import SimpleNamespace
        d = TMP / 'task-view-blobs'
        tree = d / 'tree'
        w(tree / '.gitignore', '/blobs\n')
        w(tree / 'bundles/evolve-proposer/prompts/10-how-to-evolve.md', 'x\n')
        st = self.step(['net-1'], 1, d)
        st.p = SimpleNamespace(runs=TMP, blobs=d / 'store')
        st.tree = tree
        st.c = SimpleNamespace(static_dir=TMP / 'run-statics', statics={'ae-session': 'a'})
        job = st.jobs[0]
        st.tree_links_blobs = bool(aerules.tree_blob_links(tree))
        self.assertFalse(st.tree_links_blobs)
        self.assertNotIn('/plugins/blobs', [b[1] for b in st._task_binds(job)])
        data = w(tree / 'ref/assets/data.sqlite', 'not really a database')
        name = aerules.blob_name(data)
        (tree / 'blobs').mkdir(exist_ok=True)
        shutil.move(str(data), str(tree / 'blobs' / name))
        data.symlink_to(aerules.blob_link(data, tree, name))
        st.tree_links_blobs = bool(aerules.tree_blob_links(tree))
        self.assertTrue(st.tree_links_blobs)
        self.assertIn([str(d / 'store'), '/plugins/blobs', 'ro'], st._task_binds(job))

    def test_a_task_without_its_own_services_has_no_session(self):
        """r2's G40: a task whose own services did not start has no session and no verification: it ended on a
        failure of the infrastructure (an evaluation of it is no result; in an evolve step it counts 0)."""
        from types import SimpleNamespace
        from ae.step import task_service_failure
        d = TMP / 'no-service'
        st = self.step(['net-1'], 1, d)
        st.s = SimpleNamespace(idx='1', ckpt='c' * 40)
        st.p = SimpleNamespace(runs=TMP)
        st.kind, st.told = 'evaluate', {'AE_STEP_KIND': 'evaluate'}
        calls = []
        st.c = SimpleNamespace(start_task_services=lambda *a: ({}, {'ehr': 'adding the layer failed;\ndocker says: x'}),
                               add_view=lambda *a: calls.append('view'), drop_view=lambda *a: None,
                               stop_task_services=lambda *a: calls.append('stop'), clean_services=lambda *a: None,
                               vacate=lambda *a: calls.append('vacate'))

        def never(*a, **kw):
            raise AssertionError('no session and no verification without the task\'s own services')
        st._task_session = st._verify = never
        job = st.jobs[0]
        job.user, job.net = 'task-1', 'net-1'
        meta = st._task(job)
        self.assertEqual(meta['infra_error'], 'TASK_SERVICE: ehr did not start: adding the layer failed; docker says: x')
        self.assertNotIn('exit_code', meta)
        self.assertIsNone(meta.get('environment_reward'))
        self.assertEqual(calls, ['stop', 'vacate'])                    # what it began is cleaned away all the same
        self.assertEqual(read_json(d / 'task-1/engine/meta.json')['infra_error'], meta['infra_error'])
        self.assertEqual(task_service_failure({'b': 'two', 'a': 'one'}), 'TASK_SERVICE: a did not start: one; b did not start: two')

    def test_a_tasks_phase_goes_on_task_by_task(self):
        d = TMP / 'slots-b'
        st = self.step(['net-1'], 5, d)

        def meta(i: int, **kw) -> None:
            w(d / f'task-{i}/workdir/x', 'x')
            write_json(d / f'task-{i}/engine/meta.json', {'task': f'task-{i}', 'task_id': f'task_a_t{i}', 'task_hash': f'h{i}',
                                                          'started_at': 't0', 'ended_at': 't1', **kw})
        meta(1)                                             # done: kept
        meta(2, infra_error='SERVER')                       # ended on the infrastructure: done again
        w(d / 'task-3/dsh_home/sessions/x', 'x')            # killed in its session: done again
        meta(4, task_hash='other')                          # another task's: done again
        kept = st._keep_done()                              # task-5 had not begun: done again, nothing to put aside
        self.assertEqual(sorted(kept), [1])
        self.assertTrue((d / 'task-1/workdir/x').is_file())
        self.assertFalse(any((d / f'task-{i}').exists() for i in (2, 3, 4, 5)))
        self.assertEqual(sorted(x.name.split('-', 1)[1] for x in (d / 'unfinished').iterdir()), ['task-2', 'task-3', 'task-4'])
        self.assertEqual(read_json(d / 'step.json')['resumed'][0]['kept'], ['task-1'])
        self.assertEqual(read_json(d / 'step.json')['resumed'][0]['again'], ['task-2', 'task-3', 'task-4', 'task-5'])

    def test_the_firewall_by_slot(self):
        from types import SimpleNamespace
        from ae import firewall
        from ae.cluster import Holder, Service
        holders = {'net-1': Holder('net-1', 'c1', ip='10.231.0.10', egress='172.31.0.250', lan='10.231.1.2'),
                   'net-2': Holder('net-2', 'c2', ip='10.231.0.11', egress='172.31.0.249', lan='10.231.2.2'),
                   'proposer': Holder('proposer', 'c3', ip='10.231.0.12', egress='172.31.0.248')}
        calc = Service('calc_mcp', 'c4', 'plugin', ip='10.231.0.13', egress='172.31.0.247')
        shop = Service('task-7.shop', 'c5', 'task', egress='172.31.0.246', lan='10.231.2.3', user='task-7', net='net-2')
        rules = [' '.join(r) for r in firewall.forward_rules(SimpleNamespace(
            holders=holders, services={'calc_mcp': calc}, task_services={'task-7.shop': shop}))]
        # a task's own service: from the slot its task is done on, and from nowhere else
        self.assertIn('-s 10.231.2.2 -d 10.231.2.3 -j RETURN', rules)
        self.assertNotIn('-s 10.231.1.2 -d 10.231.2.3 -j RETURN', rules)
        self.assertLess(rules.index('-s 10.231.2.2 -d 10.231.2.3 -j RETURN'), rules.index('-d 10.231.2.3 -j DROP'))
        # nobody opens a connection to a slot or to the proposer; a plugin service accepts the slots and the proposer
        for ip in ('10.231.0.10', '10.231.1.2', '10.231.0.11', '10.231.2.2', '10.231.0.12'):
            self.assertIn(f'-d {ip} -j DROP', rules)
        for ip in ('10.231.0.10', '10.231.0.11', '10.231.0.12'):
            self.assertLess(rules.index(f'-s {ip} -d 10.231.0.13 -j RETURN'), rules.index('-d 10.231.0.13 -j DROP'))

    @unittest.skipUnless(os.geteuid() == 0, 'needs root (network namespaces)')
    def test_a_slot_is_given_back_empty(self):
        from types import SimpleNamespace
        from ae.cluster import Cluster, _netns_strays
        holder = subprocess.Popen(['unshare', '--net', 'sleep', '60'])
        stray = None
        try:
            for _ in range(50):
                if os.readlink(f'/proc/{holder.pid}/ns/net') != os.readlink('/proc/self/ns/net'):
                    break
                import time
                time.sleep(0.05)
            self.assertEqual(_netns_strays(holder.pid), [])
            stray = subprocess.Popen(['nsenter', f'--net=/proc/{holder.pid}/ns/net', 'sleep', '60'])
            for _ in range(50):
                if _netns_strays(holder.pid):
                    break
                import time
                time.sleep(0.05)
            self.assertEqual(_netns_strays(holder.pid), [stray.pid])
            Cluster.vacate(SimpleNamespace(holders={'net-1': SimpleNamespace(pid=holder.pid)}), 'net-1', 'task-3')
            self.assertEqual(stray.wait(timeout=10), -9)
            self.assertIsNone(holder.poll())                # the holder itself stays
        finally:
            for x in (holder, stray):
                if x is not None and x.poll() is None:
                    x.kill()
                    x.wait()


class Models(unittest.TestCase):
    """The models' endpoints and keys are in one file of the host, models.yml, and nowhere in a process (r3 grills
    G35): the roles' models and the tasks' judges are resolved against it."""

    def setUp(self):
        self.file = models_yml(TMP / f'models-{self._testMethodName}.yml', [
            {'id': 'qwen', 'provider': 'deepseek', 'base_url': 'http://h:1/anthropic',
             'models': [{'id': 'qwen3.8-27b', 'contextWindow': 262144}], 'api_key': 'qwen-key\n'},
            {'id': 'deepseek', 'provider': 'deepseek', 'api_key': 'ds-key'},
            {'id': 'relay', 'provider': 'openai', 'base_url': 'https://relay.example/v1', 'key_env': 'MY_KEY',
             'models': [{'id': 'gpt-5.4'}, {'id': 'gpt-5.5'}], 'api_key': 'relay-key'}])
        os.environ['AE_MODELS'] = str(self.file)

    def tearDown(self):
        os.environ.pop('AE_MODELS', None)

    def test_parse(self):
        m = models.parse('deepseek/qwen3.8-27b,low')
        self.assertEqual((m.provider, m.name, m.effort, m.dsh_provider), ('deepseek', 'qwen3.8-27b', 'low', 'deepseek-official'))
        self.assertIsNone(models.parse('anthropic/claude-opus-5-5').effort)
        for bad in ('qwen', '/x', 'a/', ''):
            with self.assertRaises(AeError):
                models.parse(bad)

    def test_resolve_picks_the_endpoint_that_lists_the_model(self):
        m = models.resolve('deepseek/qwen3.8-27b,low')
        self.assertEqual((m.base_url, m.key, m.key_env, m.endpoint), ('http://h:1/anthropic', 'qwen-key', 'AE_QWEN_API_KEY', 'qwen'))
        self.assertEqual(m.info['contextWindow'], 262144)
        m = models.resolve('deepseek/deepseek-v4-pro,high')        # not listed: the endpoint that lists none
        self.assertEqual((m.base_url, m.key, m.key_env), (None, 'ds-key', 'DEEPSEEK_API_KEY'))
        m = models.resolve('openai/gpt-5.4')
        self.assertEqual((m.key, m.key_env, m.endpoint), ('relay-key', 'MY_KEY', 'relay'))
        for spec in ('anthropic/claude-opus-5-5,high', 'openai/gpt-5'):         # no endpoint; an endpoint that lists others
            with self.assertRaises(AeError) as c:
                models.resolve(spec)
            self.assertIn(f'no model endpoint serves {spec.split(",")[0]}', str(c.exception))
            self.assertNotIn('relay-key', str(c.exception))
        self.assertNotIn('qwen-key', repr(models.resolve('deepseek/qwen3.8-27b')))     # a key is never printed

    def test_the_file(self):
        """600, a list of endpoints with a key each; without the file there is no endpoint."""
        self.file.chmod(0o644)
        with self.assertRaises(AeError) as c:
            models.endpoints()
        self.assertIn('chmod 600', str(c.exception))
        self.file.chmod(0o600)
        for bad in ('- id: a\n', 'endpoints: {}\n', 'endpoints: [{id: a, provider: openai}]\n',
                    'endpoints: [{id: a, provider: openai, api_key: k, surprise: 1}]\n',
                    'endpoints: [{id: a, provider: openai, api_key: k}, {id: a, provider: openai, api_key: k}]\n',
                    'endpoints: [{id: a, provider: openai, api_key: k, models: [gpt]}]\n'):
            w(self.file, bad, 0o600)
            with self.assertRaises(AeError, msg=bad):
                models.endpoints()
        self.file.unlink()
        self.assertEqual(models.endpoints(), [])
        with self.assertRaises(AeError) as c:
            models.resolve('deepseek/deepseek-v4-pro')
        self.assertIn('Endpoints it has: none', str(c.exception))

    def test_web_search_key(self):
        self.assertEqual(models.web_search_env(), {'DEEPSEEK_API_KEY': 'ds-key'})

    def test_a_judge_and_the_keys(self):
        """A task's verify_last gets its judge in its environment; no commit may hold a key of an endpoint."""
        self.assertEqual(models.judge_env('openai/gpt-5.4,low'), {
            'AE_JUDGE_PROVIDER': 'openai', 'AE_JUDGE_BASE_URL': 'https://relay.example/v1', 'AE_JUDGE_API_KEY': 'relay-key',
            'AE_JUDGE_MODEL': 'gpt-5.4', 'AE_JUDGE_EFFORT': 'low'})
        self.assertEqual(models.judge_env('deepseek/deepseek-v4-pro')['AE_JUDGE_BASE_URL'], '')
        self.assertEqual(models.judge_env('deepseek/deepseek-v4-pro')['AE_JUDGE_EFFORT'], '')
        self.assertEqual(sorted(k for _what, k in models.secrets()), ['ds-key', 'qwen-key', 'relay-key'])
        self.assertEqual(taskconf.parse_engine('judge: openai/gpt-5.4 , low\n', 'x')['judge'], 'openai/gpt-5.4,low')
        self.assertIsNone(taskconf.parse_engine(None, 'x')['judge'])
        for bad in ('judge: gpt-5.4\n', 'judge: [openai/gpt-5.4]\n'):
            with self.assertRaises(AeError):
                taskconf.parse_engine(bad, 'x')

    def test_a_judge_served_under_another_name(self):
        """An endpoint that has no model of the name the tasks ask for may still serve their judge (r3 grills G50): the
        model's declaration says the name and the efforts the endpoint is asked with. That is a judge's alone. Judges
        that are not asked as the tasks name them have a key of their own (G51: judges_key)."""
        other = [{'id': 'gpt-5.4', 'served_as': 'flash-3rd'},
                 {'id': 'gpt-5.5', 'served_as': 'flash-3rd', 'efforts': {'medium': 'high'}}, {'id': 'gpt-5.6'}]
        models_yml(self.file, [{'id': 'deepseek', 'provider': 'deepseek', 'api_key': 'ds-key'},
                               {'id': 'other', 'provider': 'openai', 'base_url': 'https://other.example/v1', 'models': other,
                                'api_key': 'other-key'}])
        env = models.judge_env('openai/gpt-5.5,medium')
        self.assertEqual(env, {'AE_JUDGE_PROVIDER': 'openai', 'AE_JUDGE_BASE_URL': 'https://other.example/v1',
                               'AE_JUDGE_API_KEY': 'other-key', 'AE_JUDGE_MODEL': 'flash-3rd', 'AE_JUDGE_EFFORT': 'high'})
        for spec, asked in (('openai/gpt-5.5,high', ('flash-3rd', 'high')),        # an effort that is not mapped: as it is
                            ('openai/gpt-5.5', ('flash-3rd', '')), ('openai/gpt-5.4,low', ('flash-3rd', 'low')),
                            ('openai/gpt-5.6,medium', ('gpt-5.6', 'medium')),      # a model served under its own name
                            ('deepseek/deepseek-v4-pro,high', ('deepseek-v4-pro', 'high'))):
            env = models.judge_env(spec)
            self.assertEqual((env['AE_JUDGE_MODEL'], env['AE_JUDGE_EFFORT']), asked, spec)
        m = models.resolve('openai/gpt-5.5,medium', judge=True)
        self.assertEqual((m.name, m.effort, m.spec, m.asked), ('gpt-5.5', 'medium', 'openai/gpt-5.5,medium', ('flash-3rd', 'high')))
        self.assertEqual(m.info, {'id': 'gpt-5.5'})             # (what a profile would be given of it has neither field)
        # a session's model is the one configs.json names: one that is served under another name is refused
        for spec in ('openai/gpt-5.5,medium', 'openai/gpt-5.4'):
            with self.assertRaises(AeError) as c:
                models.resolve(spec)
            self.assertIn('served under another name', str(c.exception))
            self.assertNotIn('other-key', str(c.exception))
        self.assertEqual(models.resolve('openai/gpt-5.6').asked, ('gpt-5.6', ''))
        # the key of a set of judges: none where each is asked as the tasks name it; else one that tells them apart
        self.assertEqual(models.judges_key(['openai/gpt-5.6,medium', 'deepseek/deepseek-v4-pro', None]), '')
        self.assertEqual(models.judges_key([]), '')
        k = models.judges_key(['openai/gpt-5.5,medium', 'openai/gpt-5.4,low', 'openai/gpt-5.6'])
        self.assertRegex(k, r'^\+j[0-9a-f]{10}$')
        self.assertEqual(k, models.judges_key(['openai/gpt-5.4,low', 'openai/gpt-5.5,medium', 'openai/gpt-5.5,medium']))
        self.assertNotEqual(k, models.judges_key(['openai/gpt-5.4,low']))
        other[1]['efforts'] = {'medium': 'max'}                 # the same name asked with another effort: another key
        models_yml(self.file, [{'id': 'other', 'provider': 'openai', 'base_url': 'https://other.example/v1', 'models': other,
                                'api_key': 'other-key'}])
        self.assertNotEqual(k, models.judges_key(['openai/gpt-5.5,medium', 'openai/gpt-5.4,low']))
        for bad in ({'id': 'm', 'served_as': 3}, {'id': 'm', 'served_as': ' '}, {'id': 'm', 'efforts': ['high']},
                    {'id': 'm', 'efforts': {}}, {'id': 'm', 'efforts': {'medium': 2}}):
            models_yml(self.file, [{'id': 'e', 'provider': 'openai', 'base_url': 'https://e/v1', 'models': [bad], 'api_key': 'k'}])
            with self.assertRaises(AeError, msg=str(bad)):
                models.endpoints()

    def test_patch_rows(self):
        m = models.resolve('deepseek/qwen3.8-27b,low')
        rows = {r['id']: r for r in dshcfg.model_rows(m)}
        self.assertEqual(rows['agent-default-model']['config'], {'provider': 'deepseek-official', 'model': 'qwen3.8-27b', 'reasoningEffort': 'low'})
        self.assertEqual(rows['llm-deepseek']['config']['baseURL'], 'http://h:1/anthropic')
        self.assertEqual(rows['llm-deepseek']['config']['apiKeyEnv'], 'AE_QWEN_API_KEY')
        self.assertEqual(rows['llm-deepseek']['config']['retryPolicy']['mode'], 'normal')
        rows = {r['id']: r for r in dshcfg.model_rows(models.resolve('openai/gpt-5.5'))}
        self.assertEqual(rows['llm-pi-ai']['config']['providers']['openai']['apiKeyEnv'], 'MY_KEY')
        text = dshcfg.patch(model=m, workspace='/w', native_tools=['shell', 'files'], session={'role': 'task'}, rows={'x': {'a': 1}},
                            persona='You are an agent.')
        self.assertNotIn('qwen-key', text)
        data = {r['id']: r for r in yaml.safe_load(text)}
        self.assertEqual(data['sandbox-policy']['config']['mode'], 'danger-full-access')
        self.assertEqual(data['approval']['config']['policy'], 'never')
        self.assertTrue(data['tool-web']['disabled'] and data['tool-goal']['disabled'])
        self.assertNotIn('tool-bash', data)
        self.assertEqual(data['x']['config'], {'a': 1})
        # the line a role's system prompt opens with is the engine's, in the session's patch (r3 grills D26)
        self.assertEqual(data['system-prompt']['config'], {'personaPrefix': 'You are an agent.'})
        self.assertNotIn('system-prompt', yaml.safe_load(dshcfg.patch(model=m, workspace='/w', native_tools=[], session={}))[0])
        # a proposer may start sessions of its own; the outer proposer has no web tool
        self.assertNotIn('subagents', dshcfg.PROPOSER_NATIVE_OFF)
        self.assertIn('web', dshcfg.OUTER_NATIVE_OFF)

    def test_an_endpoint_that_says_its_protocol(self):
        """A provider that is neither deepseek nor of dsh's pi-ai catalog is a custom route of llm-pi-ai, and dsh has
        to be told the protocol such a route speaks. models.yml says it (`api`), the session's patch carries it; the
        model's declaration goes to dsh as it is (r3 grills G85, D145)."""
        decl = {'id': 'm-1', 'name': 'M 1', 'contextWindow': 131072, 'maxTokens': 65536, 'input': ['text'],
                'reasoningEfforts': {'off': 'none', 'high': 'high'}, 'compat': {'maxTokensField': 'max_tokens'}}
        maas = {'id': 'maas', 'provider': 'maas', 'api': 'openai-completions', 'base_url': 'https://maas.example/v1',
                'models': [decl], 'api_key': 'maas-key'}
        old = yaml.safe_load(self.file.read_text())['endpoints']
        # the rows of the endpoints that say no protocol, before another endpoint is there: they stay what they were
        before = {spec: dshcfg.model_rows(models.resolve(spec)) for spec in ('deepseek/qwen3.8-27b,low', 'openai/gpt-5.5',
                                                                              'deepseek/deepseek-v4-pro,high')}
        self.assertEqual(before['deepseek/qwen3.8-27b,low'][1], {'id': 'llm-deepseek', 'config': {
            'apiKeyEnv': 'AE_QWEN_API_KEY', 'retryPolicy': dshcfg.RETRY, 'baseURL': 'http://h:1/anthropic',
            'models': [{'id': 'qwen3.8-27b', 'contextWindow': 262144}]}})
        self.assertEqual(before['openai/gpt-5.5'][1], {'id': 'llm-pi-ai', 'config': {'providers': {'openai': {
            'apiKeyEnv': 'MY_KEY', 'retryPolicy': dshcfg.RETRY, 'baseURL': 'https://relay.example/v1', 'models': [{'id': 'gpt-5.5'}]}}}})
        self.assertEqual(before['deepseek/deepseek-v4-pro,high'][1], {'id': 'llm-deepseek', 'config': {
            'apiKeyEnv': 'DEEPSEEK_API_KEY', 'retryPolicy': dshcfg.RETRY}})
        models_yml(self.file, old + [maas])
        self.assertEqual([e['api'] for e in models.endpoints()], [None, None, None, 'openai-completions'])
        for spec, rows in before.items():
            self.assertEqual(dshcfg.model_rows(models.resolve(spec)), rows, spec)
        m = models.resolve('maas/m-1,high')
        self.assertEqual((m.api, m.base_url, m.key, m.key_env, m.endpoint, m.dsh_provider, m.spec),
                         ('openai-completions', 'https://maas.example/v1', 'maas-key', 'AE_MAAS_API_KEY', 'maas', 'maas', 'maas/m-1,high'))
        self.assertNotIn('maas-key', repr(m))
        rows = {r['id']: r for r in dshcfg.model_rows(m)}
        self.assertEqual(sorted(rows), ['agent-default-model', 'llm-pi-ai'])
        self.assertEqual(rows['agent-default-model']['config'], {'provider': 'maas', 'model': 'm-1', 'reasoningEffort': 'high'})
        self.assertEqual(rows['llm-pi-ai']['config'], {'providers': {'maas': {
            'apiKeyEnv': 'AE_MAAS_API_KEY', 'retryPolicy': dshcfg.RETRY, 'api': 'openai-completions',
            'baseURL': 'https://maas.example/v1', 'models': [decl]}}})
        text = dshcfg.patch(model=m, workspace='/w', native_tools=['shell', 'files'], session={'role': 'task'})
        self.assertNotIn('maas-key', text)
        data = {r['id']: r for r in yaml.safe_load(text)}
        self.assertEqual(data['llm-pi-ai']['config']['providers']['maas']['api'], 'openai-completions')
        self.assertEqual(data['llm-pi-ai']['config']['providers']['maas']['models'], [decl])
        self.assertEqual(models.resolve('maas/m-1').effort, None)
        with self.assertRaises(AeError) as c:                   # the endpoint lists its models: no other is served by it
            models.resolve('maas/m-2,high')
        self.assertIn('no model endpoint serves maas/m-2', str(c.exception))
        # a provider of the catalog may say one too (a relay that speaks another protocol than the catalog's own)
        models_yml(self.file, [{'id': 'relay', 'provider': 'openai', 'api': 'openai-responses', 'base_url': 'https://relay.example/v1',
                                'models': [{'id': 'gpt-5.5'}], 'api_key': 'relay-key'}])
        prof = dshcfg.model_rows(models.resolve('openai/gpt-5.5'))[1]['config']['providers']['openai']
        self.assertEqual((prof['api'], prof['baseURL']), ('openai-responses', 'https://relay.example/v1'))
        self.assertEqual(models.judge_env('openai/gpt-5.5,high')['AE_JUDGE_BASE_URL'], 'https://relay.example/v1')    # (a judge's is not asked it)
        # a custom provider that does not say its protocol, or has no address: no patch is written for its sessions
        for broken in ({k: v for k, v in maas.items() if k != 'api'}, {k: v for k, v in maas.items() if k != 'base_url'}):
            models_yml(self.file, [broken])
            with self.assertRaises(AeError) as c:
                dshcfg.model_rows(models.resolve('maas/m-1,high'))
            self.assertIn("model provider 'maas'", str(c.exception))
            self.assertIn('`api`', str(c.exception))
            self.assertNotIn('maas-key', str(c.exception))
        # `api` is one word of dsh's, and it is not of a deepseek endpoint (the DeepSeek adapter speaks its own protocol)
        for bad in ({**maas, 'api': 3}, {**maas, 'api': ''}, {**maas, 'api': 'openai completions'}, {**maas, 'api': ['openai-completions']},
                    {'id': 'qwen', 'provider': 'deepseek', 'api': 'openai-completions', 'base_url': 'http://h:1/anthropic', 'api_key': 'k'}):
            models_yml(self.file, [bad])
            with self.assertRaises(AeError, msg=str(bad.get('api'))) as c:
                models.endpoints()
            self.assertIn('`api`', str(c.exception))
            self.assertNotIn('maas-key', str(c.exception))


class RawResources(unittest.TestCase):
    def setUp(self):
        self.raw = raw_root(TMP / f'raw-{self._testMethodName}', {
            'have': {'data.csv': ('a,b\n', 0o644), 'README.md': ('# have\n', 0o644)},
            'key': {'the_key': ('0123456789abcdef0123\n', 0o644), 'README.md': ('# key\n', 0o644)},
            'waiting': None})

    def test_usable(self):
        self.assertEqual(sorted(rawres.usable(self.raw)), ['have', 'key'])
        self.assertIsNone(rawres.files_dir(self.raw, 'waiting'))
        self.assertIsNone(rawres.files_dir(self.raw, 'nothing'))
        self.assertEqual(rawres.secrets(self.raw), [('key', '0123456789abcdef0123')])

    def test_request_new_and_again(self):
        req = {'id': 'drugbank-full-database', 'title': 'DrugBank', 'source': 'DrugBank', 'where': 'https://x',
               'what_to_do': 'Apply for the academic licence and download the XML.', 'what_goes_in_files': 'The archive.',
               'purpose': 'A drug database.', 'license': 'academic', 'scripts': ['get.sh']}
        scripts = w(TMP / 'req-scripts/get.sh', '#!/bin/sh\n').parent
        made = rawres.request(self.raw, req, scripts, by='run-1/step-1')
        self.assertEqual((made['get'], made['new'], made['dir']), (1, True, 'raw_resources/drugbank-full-database/get_1'))
        d = self.raw / 'drugbank-full-database/get_1'
        text = (d / 'request_human.md').read_text()
        for part in ('# Request: DrugBank', '- raw resource: `drugbank-full-database`', '## What to do', 'get_1/get.sh',
                     '`status` to `可用`', '`get_idx` to `1`', '- license: academic'):
            self.assertIn(part, text)
        self.assertTrue((d / 'files').is_dir() and (d / 'get.sh').is_file())
        entry = lambda rid: next(e for e in rawres.index(self.raw) if e['id'] == rid)          # noqa: E731
        self.assertEqual(entry('drugbank-full-database'), {'id': 'drugbank-full-database', 'status': '不可用', 'get_idx': None,
                                                           'note': 'human 正在找'})
        for part in ('## When it cannot be got', 'write the `note`', '`human 正在找`'):
            self.assertIn(part, text)
        # one open request a resource: asking again makes nothing
        with self.assertRaises(AeError) as c:
            rawres.request(self.raw, {**req, 'scripts': []}, by='run-1/step-2')
        self.assertIn('is asked for already (asked in run-1/step-1) and the person is on it', str(c.exception))
        self.assertFalse((self.raw / 'drugbank-full-database/get_2').exists())
        # the person could not get it: the note says so, and what to use instead
        idx = rawres.index(self.raw)
        next(e for e in idx if e['id'] == 'drugbank-full-database')['note'] = '去找了，没有学术授权；可以换 openFDA'
        w(self.raw / 'index.json', json.dumps(idx, ensure_ascii=False))
        with self.assertRaises(AeError) as c:
            rawres.request(self.raw, {**req, 'scripts': []})
        self.assertIn('is not coming', str(c.exception))
        self.assertIn('可以换 openFDA', str(c.exception))
        # an update of a usable resource: the next get; its current files stay in use while the person works
        made = rawres.request(self.raw, {**req, 'id': 'have', 'scripts': []}, by='run-1/step-3')
        self.assertEqual((made['get'], made['new'], made['kept']), (2, False, True))
        self.assertEqual(entry('have'), {'id': 'have', 'status': '可用', 'get_idx': 1, 'note': 'human 正在找'})
        self.assertEqual(rawres.files_dir(self.raw, 'have'), self.raw / 'have/get_1/files')
        self.assertIn('stay in use until you set `get_idx` to `2`', (self.raw / 'have/get_2/request_human.md').read_text())
        with self.assertRaises(AeError):
            rawres.request(self.raw, {**req, 'id': 'have', 'scripts': []})                   # (that update is open)
        # ... unless the request says they must not be used
        made = rawres.request(self.raw, {**req, 'id': 'key', 'scripts': [], 'keep_current': False})
        self.assertEqual((made['get'], made['kept']), (2, False))
        self.assertEqual(entry('key'), {'id': 'key', 'status': '不可用', 'get_idx': None, 'note': 'human 正在找'})
        self.assertIsNone(rawres.files_dir(self.raw, 'key'))
        self.assertIn('are out of use from now on', (self.raw / 'key/get_2/request_human.md').read_text())
        with self.assertRaises(AeError):
            rawres.request(self.raw, {**req, 'id': 'other', 'scripts': [], 'keep_current': 'no'})

    def test_files_checksum(self):
        self.assertEqual(rawres.seal(self.raw), [])
        lines = (self.raw / 'have/get_1/files_checksum').read_text().splitlines()
        self.assertEqual([line.split('  ')[1:] for line in lines], [['7', 'README.md'], ['4', 'data.csv']])
        self.assertEqual(lines[1].split('  ')[0], aerules.hash_file(self.raw / 'have/get_1/files/data.csv'))
        self.assertFalse((self.raw / 'waiting').exists())                     # nothing is made for one that is not usable
        self.assertEqual(rawres.seal(self.raw), [])                           # as recorded
        w(self.raw / 'have/get_1/files/data.csv', 'a,b\n1,2\n')
        w(self.raw / 'key/get_1/files/extra', 'x')
        differ = rawres.seal(self.raw)
        self.assertEqual(len(differ), 2)
        self.assertIn('have: get_1/files/ is not what its files_checksum says (1 file(s): data.csv)', differ[0])
        self.assertIn('extra', differ[1])

    def test_request_refused(self):
        ok = {'id': 'x-y', 'title': 't', 'source': 's', 'where': 'w', 'what_to_do': 'd', 'what_goes_in_files': 'f', 'purpose': 'p'}
        for change in ({'id': 'Bad Id'}, {'title': ''}, {'what_to_do': 'Send me your password.'}, {'scripts': ['../x']},
                       {'scripts': ['missing.sh']}):
            with self.assertRaises(AeError):
                rawres.request(self.raw, {**ok, **change}, TMP)
        rawres.request(self.raw, {**ok, 'what_to_do': 'Get the key. Never a password.'})
        self.assertEqual(sorted(e['id'] for e in rawres.index(self.raw)), ['have', 'key', 'waiting', 'x-y'])

    def test_lark_webhook(self):
        self.assertIsNone(rawres.lark_webhook(self.raw))
        raw = raw_root(TMP / 'raw-lark', {'lark-webhook': {'lark_webhook': ('https://open.larksuite.com/hook/abc\n', 0o600)}})
        self.assertEqual(rawres.lark_webhook(raw), 'https://open.larksuite.com/hook/abc')
        self.assertIsNone(notify.webhook(raw))          # AE_NOTIFY_WEBHOOK=off: the tests tell nobody
        sent = []

        class Answer:
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def read(self): return b'{"code": 0}'
        os.environ['AE_NOTIFY_WEBHOOK'] = 'https://example.org/hook'
        try:
            self.assertTrue(notify.send(raw, 'hello', opener=lambda req, timeout: sent.append(json.loads(req.data)) or Answer(),
                                        sleep=lambda s: None))
        finally:
            os.environ['AE_NOTIFY_WEBHOOK'] = 'off'
        self.assertEqual(sent[0]['content']['text'], 'hello')


class TaskConf(unittest.TestCase):
    def test_engine_yml(self):
        e = taskconf.parse_engine(None, 'x')
        self.assertEqual((e['profile'], e['allow']), ('headless', []))
        self.assertNotIn('goal', e['native_tools'])
        self.assertNotIn('workflow', e['native_tools'])
        self.assertIn('shell', e['native_tools'])
        e = taskconf.parse_engine('profile: web\nallow: [git, curl, docker]\nnative_tools: [files]\n', 'x')
        self.assertEqual((e['profile'], e['allow'], e['native_tools']), ('web', ['curl', 'git', 'docker'], ['files']))
        self.assertIn('goal', taskconf.parse_engine('profile: web\n', 'x')['native_tools'])
        for bad in ('profile: tui\n', 'allow: [apt]\n', 'native_tools: [telepathy]\n', 'deny: []\n', 'allow: curl\n', '- a\n'):
            with self.assertRaises(AeError):
                taskconf.parse_engine(bad, 'x')
        # the raw resources a task's verify_last reads
        self.assertEqual(taskconf.parse_engine(None, 'x')['verify_raw_resources'], [])
        self.assertEqual(taskconf.parse_engine('verify_raw_resources: [model-deepseek, judge-2, model-deepseek]\n', 'x')
                         ['verify_raw_resources'], ['model-deepseek', 'judge-2'])
        for bad in ('verify_raw_resources: model-deepseek\n', 'verify_raw_resources: [Model_X]\n', 'verify_raw_resources: [1]\n',
                    'verify_raw: [model-deepseek]\n'):
            with self.assertRaises(AeError):
                taskconf.parse_engine(bad, 'x')

    def test_masks_and_rows(self):
        gates = taskconf.gates()
        self.assertEqual(sorted(gates), ['curl', 'docker', 'git', 'npm', 'pip', 'uv', 'wget'])
        self.assertNotIn('/usr/bin/git', taskconf.masks(['git']))
        if Path('/usr/bin/git').exists():
            self.assertIn('/usr/bin/git', taskconf.masks([]))
        off = {r['id'] for r in taskconf.native_tool_rows(['shell', 'files'])}
        self.assertTrue({'tool-web', 'tool-subagent', 'tool-goal'} <= off)
        self.assertFalse({'tool-bash', 'tool-jobs', 'tool-fs'} & off)

    def test_task_patch(self):
        rows = {'static_ae-session': dshcfg.session_defaults(SESSION), 'pubmed': {'maxResults': 10, 'mode': 'fast'}}
        d = TMP / 'taskpatch'
        w(d / 'task.patch.yml', 'static_ae-session:\n  task:\n    headless:\n      maxSteps: 120\npubmed:\n  maxResults: 5\n'
                                'gone:\n  x: 1\n')
        configs, warnings = taskconf.read_patch(d, rows)
        self.assertEqual(configs['pubmed'], {'maxResults': 5, 'mode': 'fast'})
        self.assertEqual(configs['static_ae-session'], {'task': {'headless': {'maxSteps': 120}}})
        self.assertEqual(len(warnings), 1)
        self.assertIn("'gone'", warnings[0])
        full = dshcfg.session_config(rows['static_ae-session'], 'task', {'workdir': '/w'}, configs['static_ae-session'], 'web')
        self.assertEqual((full['role'], full['task']['profile'], full['task']['headless']['maxSteps'], full['proposer']['maxSteps']),
                         ('task', 'web', 120, 300))
        for bad in ('static_ae-session:\n  role: proposer\n', 'static_ae-session:\n  task:\n    profile: web\n',
                    'static_ae-session:\n  task:\n    headless:\n      maxSteps: many\n', 'static_ae-session:\n  proposer:\n    maxSteps: 5\n',
                    '- a\n'):
            w(d / 'task.patch.yml', bad)
            with self.assertRaises(AeError):
                taskconf.read_patch(d, rows)
        w(d / 'task.patch.yml', 'pubmed:\n  maxResult: 5\n')          # a misspelt setting: a warning, the task still runs
        self.assertEqual(len(taskconf.read_patch(d, rows)[1]), 1)
        self.assertEqual(taskconf.read_patch(TMP / 'no-such-task', rows), ({}, []))


class Rules(unittest.TestCase):
    def setUp(self):
        self.t = tree(TMP / f'rules-{self._testMethodName}')

    def problems(self, **kw) -> list[str]:
        return aerules.check_tree(self.t, lambda b: (self.t / 'blobs' / b).exists(), **kw)

    def test_a_good_tree(self):
        plugin(self.t, 'pubmed', skill='search-pubmed')
        self.assertEqual(self.problems(), [])
        self.assertEqual(aerules.plugin_dirs(self.t), ['bundles/evolve-proposer', 'pubmed'])
        self.assertEqual(aerules.task_plugins(self.t), ['pubmed'])

    def test_the_strategy_stays(self):
        """A checkpoint has the step proposers' strategy, at least one prompt file (the gate checks it on the tree a
        step proposer's commit becomes, and on the outer proposer's commit); a step proposer's own tree has none."""
        self.assertEqual(aerules.check_strategy(self.t), [])
        self.assertEqual(self.problems(), [])
        (self.t / aerules.STRATEGY_PROMPTS / '10-how.md').rename(self.t / aerules.STRATEGY_PROMPTS / '10-how.txt')
        self.assertIn('no prompt file', aerules.check_strategy(self.t)[0])
        shutil.rmtree(self.t / 'bundles')
        self.assertIn('no prompt file', aerules.check_strategy(self.t)[0])
        self.assertEqual(self.problems(), [])           # (the tree of a step proposer: the rules ask for no strategy)

    def test_who_sees_and_changes_what(self):
        """A task session sees neither the strategy nor a record; a step proposer not the strategy, and of the records
        its own cycle's; and bundles/ is not a step proposer's to change."""
        s = 'bundles/evolve-proposer'
        self.assertEqual([aerules.hidden_from_tasks(p) for p in (
            f'{s}/prompts/a.md', f'{s}/evolutions/run-1/cycle-1/outer.md', 'pubmed/evolutions/run-1/step-1/proposer.md',
            'pubmed/index.js', 'bundles/other/index.js')], [True, True, True, False, False])
        mine = ['step-4', 'step-5']
        self.assertEqual([aerules.hidden_from_step_proposer(p, 'run-2', mine) for p in (
            f'{s}/prompts/a.md', f'{s}/evolutions/run-2/cycle-1/outer.md', 'pubmed/evolutions/run-2/step-4/proposer.md',
            'pubmed/evolutions/run-2/step-5/proposer.md', 'pubmed/evolutions/run-2/step-3/proposer.md',
            'pubmed/evolutions/run-2/step-45/proposer.md', 'pubmed/evolutions/run-1/step-4/proposer.md',
            'pubmed/index.js', 'pubmed/README.md')], [True, True, False, False, True, True, True, False, False])
        self.assertEqual(aerules.step_proposer_reach(['pubmed/index.js', 'pubmed/evolutions/run-1/step-1/proposer.md']), [])
        got = aerules.step_proposer_reach(['pubmed/index.js', 'bundles/evolve-proposer/prompts/a.md', 'bundles/mine/package.json'])
        self.assertEqual(len(got), 2)
        self.assertIn('`bundles/` is not yours to change', got[0])

    def test_the_outer_proposers_commit(self):
        """It changes prompt files of the strategy and nothing else, and has its record, in which every modification
        names the evolve steps it rests on."""
        s, rc = 'bundles/evolve-proposer', 'run-2/cycle-3'
        rec = f'{s}/evolutions/{rc}/outer.md'
        good = record(['bundle-evolve-proposer'], 'abc').replace('2. reasons & evidences: r', '2. reasons & evidences: in step-7 and step-8, '
                                                                 'the records of the step proposers show a change made for one task')
        changed = [f'{s}/prompts/10-how.md', rec]
        self.assertEqual(aerules.check_outer_change(changed, {rec: good}, rc, 'abc'), [])
        self.assertEqual(aerules.check_outer_change(changed + [f'{s}/prompts/30-new.md'], {rec: good}, rc, 'abc'), [])
        for extra, why in (('pubmed/index.js', 'not yours to change'), (f'{s}/README.md', 'not yours to change'),
                           (f'{s}/prompts/sub/a.md', 'not yours to change'), (f'{s}/prompts/a.txt', 'not yours to change'),
                           ('README.md', 'not yours to change')):
            got = aerules.check_outer_change(changed + [extra], {rec: good}, rc, 'abc')
            self.assertTrue(any(extra in g and why in g for g in got), (extra, got))
        # no record; a record of another cycle; a record that names no evolve step; a record without a change
        self.assertIn('changed without its evolution record', aerules.check_outer_change(changed[:1], {}, rc, 'abc')[0])
        other = f'{s}/evolutions/run-2/cycle-2/outer.md'
        self.assertTrue(aerules.check_outer_change([changed[0], other], {other: good}, rc, 'abc'))
        got = aerules.check_outer_change(changed, {rec: record(['bundle-evolve-proposer'], 'abc')}, rc, 'abc')
        self.assertEqual(len(got), 1)
        self.assertIn('modification 1 names no evolve step', got[0])
        self.assertIn('changes no prompt file', aerules.check_outer_change([rec], {rec: good}, rc, 'abc')[0])
        self.assertIn('commit_before', aerules.check_outer_change(changed, {rec: good}, rc, 'other')[0])

    def test_nothing_of_the_validation_leaves_it(self):
        """What the outer proposer adds holds no passage of a validation task, no name of one, not where the tasks
        come from; the strategy names no kind of task. What the evolve tasks have too is no passage of the validation."""
        root = TMP / f'leak-{self._testMethodName}'
        rules = 'You have no internet access of your own: do not search or fetch anything on the internet at all.'
        w(root / 'validate-tasks/mcq/val-1/task/TASK.md', f'# Task\n{rules}\nA woman of forty comes to the clinic with a cough '
          'that has lasted for three weeks and a low fever.\n')
        w(root / 'validate-tasks/chat/val-2/verify/case.json', json.dumps({'rubric': [
            {'criterion': 'Advises the person to see a doctor today when the pain spreads to the left arm', 'points': 5}]}))
        w(root / 'evolve-tasks/mcq/task-1/task/TASK.md', f'# Task\n{rules}\nA man of sixty has had chest pain since the morning.\n')
        w(root / 'evolve-tasks/mcq/val-9/task/TASK.md', 'x')
        w(root / 'validate-tasks/mcq/val-9/task/TASK.md', 'y')          # (a name an evolve task has too is no mark)
        marks = aerules.validation_marks(root / 'validate-tasks', root / 'evolve-tasks')
        self.assertEqual(marks['kinds'], ['chat', 'mcq'])
        self.assertIn('val-1', marks['names'])
        self.assertIn('task_chat_val-2', marks['names'])
        self.assertNotIn('val-9', marks['names'])
        self.assertIn('mcq/val-9', marks['names'])
        ok = 'Act on a cause that enough sessions share. In step-4 the sessions of task_mcq_task-1 show it.'
        self.assertEqual(aerules.validation_leaks(ok, ok, marks), [])
        self.assertEqual(aerules.validation_leaks(rules, rules, marks), [])        # the evolve tasks have that passage too
        got = aerules.validation_leaks('Mind a cough that has lasted for three weeks and a low fever in the tasks.', '', marks)
        self.assertEqual(len(got), 1)
        self.assertIn('the strategy repeats a passage of a validation task', got[0])
        got = aerules.validation_leaks('', 'One criterion: advises the person to SEE a doctor today, when the pain spreads to the left arm.', marks)
        self.assertIn('your record repeats a passage', got[0])
        self.assertIn('names validation task(s): val-1', aerules.validation_leaks('As val-1 shows.', '', marks)[0])
        self.assertEqual(aerules.validation_leaks('An interval-1 rule.', '', marks), [])
        self.assertIn('task_chat_val-2', aerules.validation_leaks('', 'See task_chat_val-2.', marks)[0])
        # a kind of task is not named in the strategy; the record may name an evolve task by its id
        self.assertIn('names kind(s) of task (chat)', aerules.validation_leaks('For the chat tasks, be brief.', '', marks)[0])
        self.assertEqual(aerules.validation_leaks('', 'step-3: task_chat_task-4 and task_mcq_task-1.', marks), [])
        self.assertEqual(aerules.validation_leaks('A chatty reply is long.', '', marks), [])
        got = aerules.validation_leaks('As in MedBench.', 'medbench again', marks, ['MedBench', ''])
        self.assertEqual(len(got), 2)
        self.assertIn('names where tasks come from (MedBench)', got[0])

    def test_package(self):
        d = plugin(self.t, 'pubmed')
        w(d / 'package.json', PKG % 'other')
        self.assertTrue(any('must be the plugin id' in p for p in self.problems()))
        (d / 'package.json').unlink()
        self.assertTrue(any('no package.json' in p for p in self.problems()))
        w(self.t / 'Bad_Name/README.md', 'x')
        self.assertTrue(any('Bad_Name: a plugin name is lowercase kebab-case' in p for p in self.problems()))

    def test_skills(self):
        d = plugin(self.t, 'pubmed')
        w(d / 'skills/a-skill/SKILL.md', '---\nname: a-skill\ndescription: when: to use it\n---\nbody\n')     # `: ` unquoted
        w(d / 'skills/b-skill/SKILL.md', '---\nname: other\ndescription: "x"\n---\nbody\n')
        (d / 'skills/c-skill').mkdir()
        ps = '\n'.join(self.problems())
        self.assertIn('skills/a-skill/SKILL.md: no session would load this skill', ps)
        self.assertIn("skills/b-skill/SKILL.md: its name is 'other'", ps)
        self.assertIn('skills/c-skill: no SKILL.md', ps)
        plugin(self.t, 'aaa', skill='same')
        plugin(self.t, 'bbb', skill='same')
        self.assertTrue(any('bbb: its skill `same` has the name of a skill of aaa' in p for p in self.problems()))

    def test_services_and_blobs(self):
        d = plugin(self.t, 'calc')
        svc = d / 'back/mcp'
        w(svc / 'run_service.sh', '#!/bin/sh\n')
        ps = '\n'.join(self.problems())
        for part in ('back/mcp: no build/Dockerfile', 'back/mcp: no service-image.tar.zst', 'service.yml is missing'):
            self.assertIn(part, ps)
        w(svc / 'build/Dockerfile', 'FROM python:3.12-slim\n')
        w(svc / 'service.yml', 'cpus: 1\nmem_limit: 512m\nmem_request: 1g\nports: [8000]\n')
        tar = w(svc / 'service-image.tar.zst', 'not really an image')
        ps = '\n'.join(self.problems())
        self.assertIn('service-image.tar.zst must be a blob link', ps)
        self.assertIn('mem_request is more than mem_limit', ps)
        w(svc / 'service.yml', 'cpus: 0.5\nmem_limit: 512m\nmem_request: 100m\nports: [8000]\nenvironment: {A: 1}\n')
        name = aerules.blob_name(tar)
        self.assertTrue(name.endswith('.tar.zst') and aerules.blob_matches(tar, name))
        shutil.move(str(tar), str(self.t / 'blobs' / name))
        tar.symlink_to(aerules.blob_link(tar, self.t, name))
        self.assertEqual(os.readlink(tar), f'../../../blobs/{name}')
        self.assertEqual(self.problems(), [])
        self.assertEqual(aerules.service_map(self.t)['calc_mcp']['blob'], name)
        self.assertEqual(aerules.tree_blob_links(self.t), {name})
        conf = aerules.read_service_yml(svc / 'service.yml')
        self.assertEqual((conf['mem_limit'], conf['ports'], conf['environment']), (512 * 2**20, [8000], {'A': '1'}))
        (self.t / 'blobs' / name).unlink()
        self.assertTrue(any('is not in the store' in p for p in self.problems()))
        w(d / 'assets/x', 'x')
        (d / 'assets/link').symlink_to('/etc/passwd')
        self.assertTrue(any('assets/link: a symlink must point to a blob' in p for p in self.problems()))

    def test_directory_blob(self):
        d = w(self.t / 'data/assets/set/a.txt', 'a').parent
        w(d / 'sub/b.txt', 'b')
        name = aerules.blob_name(d)
        self.assertTrue(name.endswith('.d') and aerules.BLOB_NAME.match(name) and aerules.blob_matches(d, name))
        w(d / 'sub/b.txt', 'changed')
        self.assertFalse(aerules.blob_matches(d, name))

    def test_raw_declaration(self):
        d = plugin(self.t, 'pubmed')
        w(d / 'raw_resources.yml', '- id: ncbi-api-key\n  mount: true\n  note: the key\n- id: pubmed-baseline\n  mount: false\n')
        self.assertEqual(aerules.mounted_raw(d), ['ncbi-api-key'])
        self.assertEqual(self.problems(raw_ids=['ncbi-api-key', 'pubmed-baseline']), [])
        self.assertTrue(any('pubmed-baseline is no raw resource of this process' in p for p in self.problems(raw_ids=['ncbi-api-key'])))
        for bad in ('- id: Bad\n', '- id: a\n  mount: yes please\n', '- id: a\n- id: a\n', '- id: a\n  path: /x\n', 'id: a\n'):
            w(d / 'raw_resources.yml', bad)
            self.assertTrue(any('raw_resources.yml' in p for p in self.problems()), bad)
            self.assertEqual(aerules.mounted_raw(d), [])

    def test_records(self):
        before = aerules.records([('pubmed/evolutions/run-1/step-1/proposer.md', 'a1'), ('pubmed/index.js', 'b1'),
                                  ('bundles/evolve-task/evolutions/run-1/step-2/proposer.md', 'c1')])
        self.assertEqual(sorted(before), ['bundles/evolve-task/evolutions/run-1/step-2/proposer.md', 'pubmed/evolutions/run-1/step-1/proposer.md'])
        self.assertEqual(aerules.check_records(before, dict(before)), [])
        gone = aerules.check_records(before, {'pubmed/evolutions/run-1/step-1/proposer.md': 'zz'})
        self.assertTrue(any('was edited' in p for p in gone) and any('is gone' in p for p in gone))

    def test_step_records(self):
        base, rs = 'c0ffee', 'run-1/step-3'
        rec = 'evolutions/run-1/step-3/proposer.md'
        changed = ['pubmed/index.js', f'pubmed/{rec}', 'bundles/evolve-task/prompts/how.md', f'bundles/evolve-task/{rec}']
        ids = ['bundle-evolve-task', 'pubmed']
        added = {f'pubmed/{rec}': record(ids, base), f'bundles/evolve-task/{rec}': record(ids, base)}
        self.assertEqual(aerules.check_step_records(changed, added, rs, base), [])
        self.assertTrue(any('pubmed: changed without its evolution record' in p
                            for p in aerules.check_step_records(changed, {f'bundles/evolve-task/{rec}': added[f'bundles/evolve-task/{rec}']}, rs, base)))
        self.assertTrue(any('`modified plugins` lacks bundle-evolve-task' in p
                            for p in aerules.check_step_records(changed, {**added, f'pubmed/{rec}': record(['pubmed'], base)}, rs, base)))
        self.assertTrue(any('`commit_before`' in p
                            for p in aerules.check_step_records(changed, {**added, f'pubmed/{rec}': record(ids, 'other')}, rs, base)))
        self.assertTrue(any('a file outside every plugin' in p for p in aerules.check_step_records(changed + ['.gitignore'], added, rs, base)))
        self.assertTrue(any("this step's records are" in p for p in aerules.check_step_records(
            changed, {**added, 'pubmed/evolutions/run-1/step-9/proposer.md': record(ids, base)}, rs, base)))
        for text, why in (('no header', 'no YAML header'), (record(ids, base).replace('proposer session id: "session-1"', 'proposer session id: ""'), 'is empty'),
                          (record(ids, base).replace('# local modifications', '# other'), 'no `# local modifications`')):
            self.assertIn(why, aerules.read_record(text)[1])
        # a removed plugin: only its record is left of it, and that is a change of the plugin
        self.assertEqual(aerules.changed_plugins(['ghost/package.json', f'ghost/{rec}']), (['ghost'], []))

    def test_tombstone(self):
        d = plugin(self.t, 'ghost', skill='g')
        w(d / 'evolutions/run-1/step-2/proposer.md', record(['ghost'], 'x'))
        for f in ('package.json', 'cordis.patch.yml'):
            (d / f).unlink()
        shutil.rmtree(d / 'skills')
        self.assertTrue(aerules.is_tombstone(d))
        self.assertEqual(self.problems(), [])
        self.assertNotIn('ghost', aerules.task_plugins(self.t))

    def test_profile_plugins(self):
        plugin(self.t, 'pubmed')
        w(self.t / 'notes/README.md', 'no package: installed nowhere')
        statics = TMP / f'statics-{self._testMethodName}'
        for n in ('ae-session', 'deepseek-harness-docs', 'clinical-norms', 'ace'):
            plugin(statics, n)
        w(statics / 'scripted-llm/back/llm/run_service.sh', '')
        names = lambda role: [f'{p.parent.name}/{p.name}' for p in aerules.profile_plugins(role, self.t, statics)]  # noqa: E731
        # no session installs the step proposers' strategy: a step proposer has it as its prompt
        self.assertEqual(names('task'), [f'{statics.name}/ae-session', f'{statics.name}/ace', f'{self.t.name}/pubmed'])
        self.assertEqual(names('proposer'), [f'{statics.name}/ae-session', f'{statics.name}/clinical-norms',
                                             f'{statics.name}/deepseek-harness-docs'])
        self.assertEqual(names('outer'), [f'{statics.name}/ae-session'])
        with self.assertRaises(aerules.RuleError):
            aerules.profile_plugins('merger', self.t, statics)

    def test_secrets(self):
        self.assertEqual(aerules.secret_problems('x = "0123456789abcdef0123"', [('key', '0123456789abcdef0123')])[0][:60],
                         'what you add holds the content of a file of the raw resource')
        self.assertEqual(aerules.secret_problems('nothing here', [('key', '0123456789abcdef0123')]), [])


class Git(unittest.TestCase):
    def setUp(self):
        self.repo = tree(TMP / f'git-{self._testMethodName}/plugins')
        plugin(self.repo, 'pubmed', skill='search')
        w(self.repo / '.gitignore', '/blobs/\n')
        self.base = gitx.init_repo(self.repo, 'initial')
        self.p = type('P', (), {'plugins': self.repo, 'blobs': self.repo / 'blobs', 'raw': raw_root(
            self.repo.parent / 'raw_resources', {'key': {'the_key': ('0123456789abcdef0123', 0o644)}}), 'id': 'unit'})()

    def commit(self, files: dict[str, str | None], message: str = 'change') -> str:
        for path, text in files.items():
            if text is None:
                (self.repo / path).unlink()
            else:
                w(self.repo / path, text)
        return gitx.commit_all(self.repo, message)

    def test_what_a_repository_ignores_comes_along(self):
        """r2's D43: the files a static plugin's git ignores (what was built in the process's copy) come into the run's
        copy of it, as hard links; a service's image is left out (the cluster reads it where it is)."""
        repo = TMP / 'ignoring'
        w(repo / '.gitignore', 'built.db\nservice-image.tar.zst\n')
        w(repo / 'bin/tool', 'x')
        gitx.init_repo(repo, 'first')
        w(repo / 'built.db', 'the index')
        w(repo / 'back/svc/service-image.tar.zst', 'an image')
        dest = TMP / 'ignoring-run'
        gitx.export(repo, gitx.rev(repo, 'HEAD'), dest)
        self.assertEqual(gitx.link_ignored(repo, dest), ['built.db'])
        self.assertEqual((dest / 'built.db').stat().st_ino, (repo / 'built.db').stat().st_ino)
        self.assertFalse((dest / 'back/svc/service-image.tar.zst').exists())
        self.assertTrue((dest / 'bin/tool').is_file())

    def test_export_strips_history(self):
        tip = self.commit({'pubmed/evolutions/run-1/step-1/proposer.md': record(['pubmed'], self.base),
                           'ghost/evolutions/run-1/step-1/proposer.md': record(['ghost'], self.base)})
        dest = self.repo.parent / 'export'
        gitx.export(self.repo, tip, dest, strip_history=True, keep=('/blobs',))
        self.assertTrue((dest / 'pubmed/skills/search/SKILL.md').is_file())
        self.assertFalse((dest / 'pubmed/evolutions').exists() or (dest / 'ghost').exists() or (dest / '.git').exists())
        inode = (dest / 'pubmed').stat().st_ino
        (dest / 'blobs').mkdir()
        gitx.export(self.repo, self.base, dest, strip_history=True, keep=('/blobs',))     # in place: containers bind it
        self.assertEqual((dest / 'pubmed').stat().st_ino, inode)
        self.assertTrue((dest / 'blobs').is_dir())
        gitx.export(self.repo, tip, self.repo.parent / 'full')
        self.assertTrue((self.repo.parent / 'full/ghost/evolutions/run-1/step-1/proposer.md').is_file())
        # what a task session sees has no strategy of the step proposers either (`drop`)
        self.assertTrue((dest / aerules.STRATEGY_PROMPTS / '10-how.md').is_file())
        gitx.export(self.repo, tip, dest, strip_history=True, keep=('/blobs',), drop=(aerules.PROPOSER_BUNDLE,))
        self.assertFalse((dest / 'bundles').exists())
        self.assertTrue((dest / 'pubmed/skills/search/SKILL.md').is_file())

    def test_a_task_tree(self):
        """What a task session sees of a checkpoint, as one name: a commit that changes the strategy or adds a record
        is the same checkpoint to it; one that changes a plugin's file is another."""
        tt = lambda c: gitx.task_tree(self.repo, c, aerules.hidden_from_tasks)      # noqa: E731
        outer = self.commit({f'{aerules.STRATEGY_PROMPTS}/10-how.md': 'another way\n',
                             f'{aerules.PROPOSER_BUNDLE}/evolutions/run-1/cycle-1/outer.md': 'r'})
        self.assertEqual(tt(outer), tt(self.base))
        rec = self.commit({'pubmed/evolutions/run-1/step-1/proposer.md': record(['pubmed'], outer)})
        self.assertEqual(tt(rec), tt(self.base))
        changed = self.commit({'pubmed/README.md': 'more\n'})
        self.assertNotEqual(tt(changed), tt(self.base))
        self.assertEqual(len(tt(changed)), 16)
        self.assertEqual(gitx.chain(self.repo, self.base, changed), [self.base, outer, rec, changed])
        self.assertEqual(gitx.chain(self.repo, changed, changed), [changed])

    def test_a_step_proposers_view_and_its_commit(self):
        """A step proposer clones a view of the repository: its own cycle's commits, each without the strategy and
        without the records of other cycles, and nothing of what came before the cycle. Its commit on the view comes
        back onto the repository's own commit, with what the view left out put in again and the names of commits in
        its record made the repository's."""
        s = aerules.PROPOSER_BUNDLE
        old = self.commit({'pubmed/evolutions/run-1/step-2/proposer.md': record(['pubmed'], self.base), 'pubmed/old.js': '1\n',
                           'gone/evolutions/run-1/step-1/proposer.md': record(['gone'], self.base)}, 'cycle 1')
        start = self.commit({f'{s}/prompts/10-how.md': 'the outer proposer wrote this\n',
                             f'{s}/evolutions/run-1/cycle-1/outer.md': 'the outer record\n'}, 'outer: a secret message')
        four = self.commit({'pubmed/index.js': 'export const a = 4\n',
                            'pubmed/evolutions/run-1/step-4/proposer.md': record(['pubmed'], start)}, 'step 4: a tool')
        hidden = lambda p: aerules.hidden_from_step_proposer(p, 'run-1', ['step-4', 'step-5'])       # noqa: E731
        is_record = lambda p: bool(aerules.RECORD.match(p))                                          # noqa: E731
        views = gitx.make_view(self.repo, start, four, hidden, is_record, 'the checkpoint this batch started from\n')
        self.assertEqual(list(views), [start, four])
        self.assertEqual(views, gitx.make_view(self.repo, start, four, hidden, is_record, 'the checkpoint this batch started from\n'))
        dest = self.repo.parent / 'view'
        gitx.view_repo(self.repo, views[four], 'run-1_cycle-2', dest)
        self.assertIsNone(gitx.rev(self.repo, 'refs/ae-view/tip'))
        # the view: two commits, the first without parents and with a message of its own; no strategy, no old record
        log = gitx.git(dest, 'log', '--format=%H %s', 'run-1_cycle-2').split('\n')
        self.assertEqual(log, [f'{views[four]} step 4: a tool', f'{views[start]} the checkpoint this batch started from'])
        files = set(gitx.git(dest, 'ls-files').split('\n'))
        self.assertIn('pubmed/index.js', files)
        self.assertIn('pubmed/old.js', files)
        self.assertIn('pubmed/evolutions/run-1/step-4/proposer.md', files)
        self.assertFalse(any(f.startswith('bundles/') or 'step-2' in f or f.startswith('gone/') for f in files), files)
        everything = gitx.git(dest, 'log', '--all', '-p', '--format=%H%n%B')
        for secret in ('the outer proposer wrote this', 'the outer record', 'a secret message', 'cycle 1', start, old, self.base):
            self.assertNotIn(secret, everything)
        # its cycle's record names the commit it started from as the view has it
        self.assertIn(f'commit_before: "{views[start]}"', (dest / 'pubmed/evolutions/run-1/step-4/proposer.md').read_text())
        # the step proposer of step 5 works in a clone of the view
        clone = self.repo.parent / 'clone'
        subprocess.run(['git', 'clone', '-q', '--no-hardlinks', str(dest), str(clone)], check=True)
        gitx.git(clone, 'checkout', '-q', '-B', 'run-1_cycle-2', views[four])
        w(clone / 'pubmed/index.js', 'export const a = 5\n')
        w(clone / 'newer/package.json', PKG % 'newer')
        w(clone / 'newer/cordis.patch.yml', '[]\n')
        w(clone / 'pubmed/evolutions/run-1/step-5/proposer.md', record(['newer', 'pubmed'], views[four]))
        w(clone / 'newer/evolutions/run-1/step-5/proposer.md', record(['newer', 'pubmed'], views[four]))
        mine = gitx.commit_all(clone, 'step 5: another tool')
        tip = gitx.fetch_branch(self.repo, clone, 'run-1_cycle-2')
        self.assertEqual(tip, mine)
        self.assertIsNone(gate.shape(self.repo, views[four], tip))
        real, problems = gitx.graft(self.repo, four, views[four], tip, hidden, is_record)
        self.assertEqual(problems, [])
        self.assertEqual(gitx.git(self.repo, 'rev-list', '--parents', '-n', '1', real).split(), [real, four])
        self.assertEqual(gitx.git(self.repo, 'show', '-s', '--format=%s', real), 'step 5: another tool')
        self.assertEqual(dict((p, st) for st, p in gitx.changed_files(self.repo, four, real)), {
            'pubmed/index.js': 'M', 'newer/package.json': 'A', 'newer/cordis.patch.yml': 'A',
            'pubmed/evolutions/run-1/step-5/proposer.md': 'A', 'newer/evolutions/run-1/step-5/proposer.md': 'A'})
        # what the view left out is there again, and the record names the repository's commit
        self.assertEqual(gitx.show(self.repo, real, f'{s}/prompts/10-how.md'), 'the outer proposer wrote this\n')
        self.assertEqual(gitx.show(self.repo, real, 'gone/evolutions/run-1/step-1/proposer.md'), record(['gone'], self.base))
        self.assertIn(f'commit_before: "{four}"', gitx.show(self.repo, real, 'pubmed/evolutions/run-1/step-5/proposer.md'))
        self.assertEqual(gate.record_problems(self.p, four, real, 'run-1/step-5'), [])
        self.assertEqual(aerules.check_strategy(self.repo.parent / 'nowhere')[0][:23], 'bundles/evolve-proposer')
        # the next step's view shows that commit as the step proposer made it
        again = gitx.make_view(self.repo, start, real, hidden, is_record, 'the checkpoint this batch started from\n')
        self.assertEqual(again[real], mine)
        # a commit that holds a file where the view left one out is refused
        w(clone / 'bundles/evolve-proposer/prompts/10-how.md', 'my own strategy\n')
        w(clone / 'pubmed/evolutions/run-1/step-2/proposer.md', 'a record of another cycle\n')
        bad = gitx.fetch_branch(self.repo, clone, 'run-1_cycle-2') if gitx.commit_all(clone, 'reaching') else None
        real, problems = gitx.graft(self.repo, four, views[four], bad, hidden, is_record)
        self.assertIsNone(real)
        self.assertEqual(sorted(x.split(':')[0] for x in problems),
                         ['bundles/evolve-proposer/prompts/10-how.md', 'pubmed/evolutions/run-1/step-2/proposer.md'])
        # nothing of all this moved a branch of the repository or touched its working tree
        self.assertEqual(gitx.rev(self.repo, 'HEAD'), four)
        self.assertEqual(gitx.git(self.repo, 'status', '--porcelain'), '')

    def test_fetch_and_shape(self):
        clone = self.repo.parent / 'clone'
        subprocess.run(['git', 'clone', '-q', str(self.repo), str(clone)], check=True)
        gitx.git(clone, 'checkout', '-q', '-B', 'run-1_cycle-1', self.base)
        self.assertEqual(gitx.fetch_branch(self.repo, clone, 'run-1_cycle-1'), self.base)
        self.assertIsNone(gitx.fetch_branch(self.repo, clone, 'no-such-branch'))
        w(clone / 'pubmed/README.md', 'one')
        one = gitx.commit_all(clone, 'one')
        self.assertEqual(gitx.fetch_branch(self.repo, clone, 'run-1_cycle-1'), one)
        self.assertIsNone(gate.shape(self.repo, self.base, one))
        w(clone / 'pubmed/README.md', 'two')
        two = gitx.commit_all(clone, 'two')
        gitx.fetch_branch(self.repo, clone, 'run-1_cycle-1')
        self.assertIn('2 commits', gate.shape(self.repo, self.base, two))
        self.assertIsNone(gitx.rev(self.repo, 'refs/heads/run-1_cycle-1'))        # nothing of the repository's moved
        self.assertEqual(dict((p, s) for s, p in gitx.changed_files(self.repo, self.base, two)), {'pubmed/README.md': 'A'})

    def test_gate_records_and_secrets(self):
        rs = 'run-1/step-1'
        tip = self.commit({'pubmed/index.js': 'export const name = "pubmed"\n'})
        self.assertTrue(any('pubmed: changed without its evolution record' in x for x in gate.record_problems(self.p, self.base, tip, rs)))
        ok = self.commit({'pubmed/evolutions/run-1/step-1/proposer.md': record(['pubmed'], self.base)})
        self.assertEqual(gate.record_problems(self.p, self.base, ok, rs), [])
        self.assertEqual(gate.secret_problems(self.p, self.base, ok), [])
        self.assertEqual([x for x in gate.tree_problems(self.p, self.repo, ok)], [])
        edited = self.commit({'pubmed/evolutions/run-1/step-1/proposer.md': record(['pubmed'], self.base) + 'more\n'})
        self.assertTrue(any('was edited' in x for x in gate.record_problems(self.p, ok, edited, 'run-1/step-2')))
        leaked = self.commit({'pubmed/config.js': 'const KEY = "0123456789abcdef0123"\n'})
        self.assertTrue(any('raw resource `key`' in x for x in gate.secret_problems(self.p, ok, leaked)))
        model = self.commit({'pubmed/llm.js': 'const KEY = "key-of-the-tests-endpoint"\n'})         # (models.yml of the tests)
        self.assertEqual(gate.secret_problems(self.p, leaked, model),
                         ['what you add holds the key of the model endpoint x: no commit holds a key'])
        big = self.commit({'pubmed/assets/big.bin': 'x' * (aerules.GIT_FILE_LIMIT + 1)})
        self.assertTrue(any('MB in git' in x for x in gate.tree_problems(self.p, self.repo, big)))
        link = self.repo / 'pubmed/assets/data.csv'
        link.symlink_to('../../blobs/' + 'a' * 64 + '.csv')
        image = self.repo / 'pubmed/back/api/service-image.tar.zst'
        image.parent.mkdir(parents=True)
        image.symlink_to('../../../blobs/' + 'b' * 64 + '.tar.zst')
        (self.repo / 'pubmed/assets/elsewhere').symlink_to('/etc/hostname')
        linked = gitx.commit_all(self.repo, 'blob links')
        self.assertEqual(gitx.blob_links(self.repo, linked), {'a' * 64 + '.csv', 'b' * 64 + '.tar.zst'})
        self.assertEqual(gitx.service_images(self.repo, linked), {('pubmed', 'api'): 'b' * 64 + '.tar.zst'})
        self.assertEqual(gitx.service_images(self.repo, ok), {})

    def test_a_refused_commit_leaves_nothing(self):
        clone = self.repo.parent / 'clone'
        subprocess.run(['git', 'clone', '-q', '--no-hardlinks', str(self.repo), str(clone)], check=True)
        gitx.git(clone, 'checkout', '-q', '-B', 'run-1_cycle-1', self.base)
        w(clone / 'pubmed/config.js', 'const KEY = "0123456789abcdef0123"\n')
        tip = gitx.commit_all(clone, 'a key')
        self.assertEqual(gitx.fetch_branch(self.repo, clone, 'run-1_cycle-1'), tip)
        self.assertEqual(gitx.git(self.repo, 'cat-file', '-t', tip), 'commit')          # the fetch brought it in
        gitx.forget_unreachable(self.repo)
        self.assertNotEqual(subprocess.run(['git', '-C', str(self.repo), 'cat-file', '-e', tip], capture_output=True).returncode, 0)
        self.assertEqual(gitx.git(self.repo, 'fsck', '--unreachable', '--no-reflogs', '--no-progress'), '')
        self.assertEqual(gitx.rev(self.repo, 'HEAD'), self.base)


class Transcripts(unittest.TestCase):
    EVENTS = [
        {'type': 'session', 'data': {}},
        {'type': 'request/header', 'data': {'header': {'tools': [{'name': 'bash'}, {'name': 'skill'}, {'name': 'mcp__calc__sum'}]}}},
        {'type': 'system/message', 'data': {'message': {'content': [{'type': 'text', 'text': 'You are...'}]}}},
        {'type': 'user/message', 'data': {'content': [{'type': 'text', 'text': 'Do the task'}]}},
        {'type': 'step/start', 'data': {'step': 1}},
        {'type': 'tool/call', 'data': {'name': 'skill', 'callId': 'a', 'arguments': '{"name": "exact"}'}},
        {'type': 'tool/result', 'data': {'step': 1, 'message': {'toolCallId': 'a', 'content': [{'type': 'text', 'text': 'loaded'}]}}},
        {'type': 'step/start', 'data': {'step': 2}},
        {'type': 'tool/call', 'data': {'name': 'mcp__calc__sum', 'callId': 'b', 'arguments': {'numbers': ['1']}}},
        {'type': 'tool/result', 'data': {'step': 2, 'message': {'toolCallId': 'b', 'isError': True, 'content': [{'type': 'text', 'text': 'boom'}]}}},
        {'type': 'tool/call', 'data': {'name': 'skill', 'callId': 'c', 'arguments': '{"name": "missing"}'}},
        {'type': 'tool/result', 'data': {'step': 2, 'message': {'toolCallId': 'c', 'isError': True, 'content': []}}},
        {'type': 'turn/end', 'data': {'reason': {'kind': 'completed'}}},
    ]

    def test_facts(self):
        f = aetranscript.facts(self.EVENTS)
        self.assertEqual((f['steps'], f['tools'], f['skills']), (2, {'skill': 2, 'mcp__calc__sum': 1}, {'exact': 1}))
        self.assertEqual(f['offered'], ['bash', 'skill', 'mcp__calc__sum'])
        self.assertEqual([(e['tool'], e['error']) for e in f['tool_errors']], [('mcp__calc__sum', 'boom'), ('skill', '')])
        self.assertIsNone(f['infra_error'])
        failed = self.EVENTS[:-1] + [{'type': 'turn/end', 'data': {'reason': {'kind': 'error', 'error': {'code': 'SERVER', 'message': '500'}}}}]
        self.assertEqual(aetranscript.facts(failed)['infra_error'], 'SERVER: 500')
        own = self.EVENTS[:-1] + [{'type': 'turn/end', 'data': {'reason': {'kind': 'error', 'error': {'code': 'INVALID_TOOL_CALL'}}}}]
        self.assertIsNone(aetranscript.facts(own)['infra_error'])
        # dsh's codes for a request the provider failed (401/403: AUTH; a status it has no name for: HTTP_<status>)
        self.assertTrue(all(aetranscript.infra_code(c) for c in ('AUTH', 'RATE_LIMIT', 'SERVER', 'TRANSPORT', 'TIMEOUT', 'QUOTA', 'HTTP_418')))
        self.assertFalse(any(aetranscript.infra_code(c) for c in ('CONTEXT_WINDOW_EXCEEDED', 'INVALID_REQUEST', 'ABORTED', None, 7)))
        md = aetranscript.markdown(self.EVENTS)
        for part in ('## tools (3)', '## system', '## user', '### tool call `mcp__calc__sum`', '### tool result (error)', '## turn end'):
            self.assertIn(part, md)

    def test_logs_and_digest(self):
        home = TMP / 'transcripts/task-1/dsh_home'
        log = w(home / 'sessions/ws/session-abc/session.v4.jsonl', '\n'.join(json.dumps(e) for e in self.EVENTS) + '\n{"type": "half')
        subprocess.run(['zstd', '-q', '--rm', str(log)], check=True)
        os.rename(str(log) + '.zst', str(log) + '.zstd')
        s = aetranscript.main_session(home)
        self.assertEqual((s['id'], len(s['events'])), ('session-abc', len(self.EVENTS)))
        d = home.parent
        w(d / 'verify_last/result.json', '{"score": 1}')
        e = digest.task_entry('task-1', 'task_a_b', d, {'dir': '/runs-data/x/task-1', 'user': 'task-1', 'exit_code': 0, 'verify_exit_code': 0,
                                                       'environment_reward': 1})
        self.assertEqual((e['steps'], e['offered'], e['verify_last']['result']), (2, ['mcp__calc__sum'], {'score': 1}))
        data = digest.write_digest(d.parent, {'run': 'run-1', 'step': 'step-1', 'kind': 'evolve', 'commit': 'c' * 40}, [e],
                                   {'exact': 'calc', 'other': 'calc'}, {'keyed_api': 'raw resource(s) not usable now'})
        self.assertEqual(data['plugin_tools_offered'], ['mcp__calc__sum'])
        md = (d.parent / 'digest.md').read_text()
        for part in ('## task-1: `task_a_b`', 'plugin tools called: mcp__calc__sum x1', 'skills loaded: exact x1',
                     'The reward of the step: 1.0000, the mean of the tasks\' `environment_reward`',
                     '1 of 1 task(s) have 1, 0 have 0, 0 are between', 'verify_last: exit 0; environment_reward: 1;',
                     'Skills no session loaded: `other`', '2 tool error(s)', 'keyed_api'):
            self.assertIn(part, md)
        # the overview comes first: a line a task, and how many tasks used each tool and skill
        self.assertLess(md.index('## Overview'), md.index('## task-1: `task_a_b`'))
        self.assertIn('| task-1 | `task_a_b` | 1 | 2 | 0 | 2 |  |', md)
        self.assertIn('- plugin tools: `mcp__calc__sum` 1 (1)', md)
        self.assertIn('- skills: `exact` 1 (1)', md)
        e2 = {**e, 'task': 'task-2', 'task_id': 'task_a_c', 'environment_reward': None, 'steps': 0, 'exit_code': 1,
              'tool_errors': [], 'infra_error': 'SERVER: 502 | bad gateway', 'tools': {}, 'skills': {}}
        e3 = {**e, 'task': 'task-3', 'task_id': 'task_c_d', 'environment_reward': 0.4375}       # a task that is scored
        rows = [x for x in digest.overview([e, e2, e3]) if x.startswith('| task-')]
        self.assertEqual(rows, ['| task-1 | `task_a_b` | 1 | 2 | 0 | 2 |  |', '| task-2 | `task_a_c` | none | 0 | 1 | 0 | SERVER |',
                                '| task-3 | `task_c_d` | 0.4375 | 2 | 0 | 2 |  |'])
        digest.write_digest(d.parent / 'three', {'run': 'run-1', 'step': 'step-2', 'kind': 'evolve', 'commit': 'c' * 40},
                            [e, e2, e3], {}, {})
        self.assertIn('The reward of the step: 0.4792, the mean', (d.parent / 'three/digest.md').read_text())
        self.assertIn('1 of 3 task(s) have 1, 1 have 0, 1 are between', (d.parent / 'three/digest.md').read_text())
        self.assertIn('- plugin tools: `mcp__calc__sum` 1 (1)', digest.overview([e, e2]))
        out = subprocess.run([str(ENGINE / 'runtime/bin/ae-transcript'), str(d), '--facts'], capture_output=True, text=True)
        self.assertEqual(json.loads(out.stdout)['steps'], 2)
        self.assertIn('session-abc', subprocess.run([str(ENGINE / 'runtime/bin/ae-transcript'), str(d), '--list'],
                                                   capture_output=True, text=True).stdout)

    def test_history(self):
        """The outer proposer's history has the cycles and what became of them; a step proposer's has its own batch's
        steps and no cycle. Both: each task's reward in each step, and how many rose and fell between two steps."""
        usage = {'tools': {'mcp__calc__sum': {'since': 'run-1/step-1', 'steps': {
            'run-1/step-1': {'tasks': 1, 'calls': 3, 'of': 2}, 'run-1/step-2': {'tasks': 0, 'calls': 0, 'of': 2},
            'run-1/step-3': {'tasks': 0, 'calls': 0, 'of': 2}}}}, 'skills': {}}
        steps = [{'step': 'run-1/step-1', 'cycle': 1, 'branch': 'run-1_cycle-1', 'commit_before': 'a' * 40, 'commit_after': 'c' * 40,
                  'tasks': ['t1', 't2'], 'reward': 0.4375, 'proposer': 'committed'}]
        h = {'cycles': [
            {'run': 'run-1', 'cycle': 1, 'branch': 'run-1_cycle-1', 'base': 'a' * 40, 'tip': 'f' * 40,
             'steps': ['run-1/step-1', 'run-1/step-2'], 'state': 'kept: the next cycle started from its last checkpoint'},
            {'run': 'run-1', 'cycle': 2, 'branch': 'run-1_cycle-2', 'base': 'f' * 40, 'tip': 'b' * 40, 'steps': ['run-1/step-3'],
             'state': 'not validated yet'}], 'steps': steps, 'usage': usage, 'batches': []}
        md = digest.render_history(h)
        for part in ('# The evolve steps so far', '`run-1_cycle-1`', '**kept: the next cycle started from its last checkpoint**',
                     '**not validated yet**', 'step-1: 1/2 (3)', 'unused for the last 2 step(s)', '(none yet)',
                     '`run-1/step-1` (cycle 1): 2 task(s), reward 0.4375; commit `cccccccccccc` (proposer: committed)',
                     '## Each task: its reward in each step', '/runs-data/validate-steps/validation.md'):
            self.assertIn(part, md)
        h['batches'] = [{'run': 'run-1', 'cycle': 1, 'steps': ['step-1', 'step-2', 'step-3'],
                         'tasks': {'task_a_one': ['0', '1', '-'], 'task_a_two': ['x', '0.25', '0.50:G']},
                         'moves': [{'from': 'step-1', 'to': 'step-2', 'rose': 1, 'fell': 0},
                                   {'from': 'step-2', 'to': 'step-3', 'rose': 1, 'fell': 0}]}]
        md = digest.render_history(h)
        for part in ('run-1 cycle 1 (step-1 .. step-3):', '- `task_a_one`: 0 1 -', '- `task_a_two`: x 0.25 0.50:G',
                     '- from step-1 to step-2: 1 task(s) rose, 0 fell'):
            self.assertIn(part, md)
        # a step proposer's: the same without the cycles, and nothing that says there are others
        own = digest.render_history({'steps': steps, 'usage': usage, 'batches': h['batches']})
        for part in ('# The evolve steps this batch has had', '`run-1/step-1`: 2 task(s), reward 0.4375; a commit (proposer: committed)',
                     '(step-1 .. step-3):', '- `task_a_two`: x 0.25 0.50:G'):
            self.assertIn(part, own)
        for part in ('cycle', 'validat', 'frontier', 'cccccccccccc', 'run-1_cycle-1'):
            self.assertNotIn(part, own.lower() if part != 'run-1_cycle-1' else own)
        self.assertEqual(digest._moves(['0', '1', 'x', '0.25', '-', '0.50:G'], ['1', '0', '1', '0.50', '1', '0.50:H']), (2, 1))
        self.assertEqual([digest.mark(r) for r in (1, 0, None, 0.4567, 0.999, 1.0)], ['1', '0', '0', '0.46', '1.00', '1'])


def tiny_pdf(path: Path, pages: list[str]) -> Path:
    """A PDF of a few pages of plain text (Helvetica), written by hand."""
    n, objs = len(pages), ['<< /Type /Catalog /Pages 2 0 R >>']
    objs.append(f'<< /Type /Pages /Kids [{" ".join(f"{4 + 2 * i} 0 R" for i in range(n))}] /Count {n} >>')
    objs.append('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>')
    for i, text in enumerate(pages):
        stream = f'BT /F1 12 Tf 72 720 Td ({text}) Tj ET'
        objs.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> '
                    f'/Contents {5 + 2 * i} 0 R >>')
        objs.append(f'<< /Length {len(stream)} >>\nstream\n{stream}\nendstream')
    out, offsets = b'%PDF-1.4\n', []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f'{i} 0 obj\n{o}\nendobj\n'.encode()
    xref = len(out)
    out += f'xref\n0 {len(objs) + 1}\n0000000000 65535 f \n'.encode() + b''.join(f'{o:010d} 00000 n \n'.encode() for o in offsets)
    out += f'trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(out)
    return path


class ClinicalNorms(unittest.TestCase):
    def test_build_and_ask(self):
        """r2's G46: build.py makes the library's index from the collection; bin/norms lists, finds, shows and reads."""
        src = TMP / 'norms-src'
        items = [{'id': 'dx-norm', 'title': 'A norm of diagnosis', 'short': 'Dx norm', 'authority': 'A body', 'year': 2020,
                  'type': 'standard', 'role': 'completion-standard', 'epa': [2], 'task_type': ['diagnosis'],
                  'path': 'methods/dx-norm', 'what': 'How a differential is made', 'done_well': 'Ranked and revisited',
                  'citation': 'A body. A norm. 2020.', 'url': 'https://x', 'access': 'open', 'collected': True},
                 {'id': 'rx-norm', 'title': 'A norm of prescribing', 'short': 'Rx norm', 'authority': 'B body', 'year': 2019,
                  'type': 'standard', 'role': 'completion-standard', 'epa': [4], 'task_type': ['prescribing'],
                  'path': 'methods/rx-norm', 'what': 'Safe orders', 'done_well': 'Checked twice', 'citation': 'B.',
                  'url': 'https://y', 'access': 'open', 'collected': False}]
        w(src / 'index.json', json.dumps({'_spine': {'2': 'Prioritize a differential diagnosis'}, 'items': items}))
        tiny_pdf(src / 'methods/dx-norm/files/dx.pdf', ['Prioritize a differential diagnosis after the encounter',
                                                        'Order the tests that change management'])
        w(src / 'methods/dx-norm/files/SOURCE.txt', 'source: somewhere')
        plug = TMP / 'norms-plugin'
        shutil.copytree(ENGINE / 'process_template/static-plugins/clinical-norms', plug)

        def build() -> dict:
            p = subprocess.run(['/usr/bin/python3', '-B', str(plug / 'build.py'), str(src)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads((plug / 'norms.json').read_text())
        info = build()
        self.assertEqual({k: info[k] for k in ('norms', 'collected', 'files', 'pages')}, {'norms': 2, 'collected': 1, 'files': 1, 'pages': 2})

        def norms(*args: str) -> str:
            p = subprocess.run([str(plug / 'bin/norms'), *args], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            return p.stdout
        self.assertIn('dx-norm', norms('list', '--epa', '2'))
        self.assertNotIn('rx-norm', norms('list', '--epa', '2'))
        self.assertIn('[not collected yet', norms('list', '--type', 'prescribing'))
        found = norms('find', 'differential', 'diagnosis')
        self.assertIn('dx-norm', found)
        self.assertIn('dx.pdf p.1', found)
        self.assertIn('[differential]', found)
        self.assertIn('p.2', norms('find', 'tests', 'management', '--epa', '2'))
        both = norms('find', 'the', 'tests')          # every word on p.2 only; p.1 has one of them: it follows
        self.assertTrue('p.2' in both and 'p.1' in both and both.index('p.2') < both.index('p.1'), both)
        self.assertIn('not collected yet', norms('show', 'rx-norm'))
        self.assertIn('Order the tests', norms('read', 'dx-norm', '--page', '2'))
        self.assertIn('Prioritize a differential diagnosis', norms('epas'))
        self.assertEqual(build()['content_sha256'], info['content_sha256'])      # the same collection, the same content
        (plug / 'norms.sqlite').unlink()
        p = subprocess.run([str(plug / 'bin/norms'), 'list'], capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('the library is not built here', p.stderr)


class Processes(unittest.TestCase):
    def test_init_and_tasks(self):
        raw = raw_root(Process('unit-init').raw, {'some-key': {'the_key': ('0123456789abcdef0123', 0o600)}})
        p = init_process('unit-init', 'deepseek/deepseek-flash,low', 'deepseek/deepseek-v4-pro')
        self.assertEqual(sorted(p.configs), ['initial_frontier', 'model_effort_proposer', 'model_effort_task', 'process_id'])
        self.assertEqual(p.frontier(), p.configs['initial_frontier'])
        self.assertEqual(gitx.rev(p.plugins, 'refs/heads/run-0'), p.frontier())
        self.assertEqual(p.all_static(), ['ae-session', 'clinical-norms', 'deepseek-harness-docs'])
        for d in ('plugins/bundles/evolve-proposer/prompts', 'plugins/blobs', 'raw_resources',
                  'tasks/evolve-tasks', 'tasks/validate-tasks', 'tasks/evaluate-tasks', 'runs-data/evolve-steps',
                  'runs-data/validate-steps', 'runs-data/evaluate-steps', 'reproduce/init', 'public', 'datasets'):
            self.assertTrue((p.dir / d).is_dir(), d)
        self.assertFalse((p.plugins / 'bundles/evolve-task').exists())
        self.assertEqual(rawres.ids(raw), ['some-key'])               # what was there before init stays
        # the roles' models are resolved against models.yml, not against the process (the outer proposer has the
        # step proposers' model)
        self.assertEqual((p.model('task').key, p.model('task').name), ('key-of-the-tests-endpoint', 'deepseek-flash'))
        self.assertEqual((p.model('outer').spec, p.model('proposer').spec), ('deepseek/deepseek-v4-pro',) * 2)
        self.assertEqual(p.validations, p.runs / 'validate-steps/validations.jsonl')
        self.assertFalse(gitx.dirty(p.plugins))
        with self.assertRaises(AeError):
            init_process('unit-init', 'deepseek/a', 'deepseek/b')
        d = new_task(p, 'evolve', 'seg-liver', 'baseline')
        self.assertTrue((d / 'task/TASK.md').is_file() and os.access(d / 'verify/verify_last.sh', os.X_OK))
        self.assertEqual(p.all_tasks(), {'task_seg-liver_baseline': 'evolve'})
        self.assertEqual(p.task_path('task_seg-liver_baseline'), ('evolve', d))
        h = p.task_hash('task_seg-liver_baseline')
        w(d / 'task/TASK.md', 'changed')
        self.assertNotEqual(p.task_hash('task_seg-liver_baseline'), h)
        self.assertEqual(taskconf.read_engine(d)['profile'], 'headless')
        self.assertEqual(taskconf.read_patch(d, {}), ({}, []))
        with self.assertRaises(AeError):
            p.task_path('task_no_such')
        v = new_task(p, 'validate', 'seg-liver', 'held-out')
        self.assertEqual(p.all_tasks(), {'task_seg-liver_baseline': 'evolve', 'task_seg-liver_held-out': 'validate'})
        self.assertEqual(p.task_path('task_seg-liver_held-out'), ('validate', v))
        with self.assertRaises(AeError):
            new_task(p, 'compare', 'seg-liver', 'x')
        shutil.copytree(d, p.task_dir('evaluate') / 'seg-liver/baseline')
        with self.assertRaises(AeError):
            p.all_tasks()                                             # a task is kept in one of the three, never in two
        with self.assertRaises(AeError):
            p.task_path('task_seg-liver_baseline')
        self.assertEqual(update_static(p), [])
        self.assertEqual(tree_hash(d), tree_hash(d))

    def test_a_prepared_plugins_directory_is_the_initial_checkpoint(self):
        p = Process('unit-prepared')
        plugin(p.plugins, 'pubmed', skill='search')
        init_process('unit-prepared', 'deepseek/a', 'deepseek/b')
        self.assertIn('pubmed/package.json', gitx.git(p.plugins, 'ls-files'))
        self.assertIn('bundles/evolve-proposer/prompts/10-how-to-evolve.md', gitx.git(p.plugins, 'ls-files'))
        self.assertNotIn('evolve-task', gitx.git(p.plugins, 'ls-files'))
        # plugins brought from a process of before: a bundle other than the strategy is not taken (the migration removes it)
        old = Process('unit-old')
        plugin(old.plugins, 'pubmed')
        w(old.plugins / 'bundles/evolve-task/package.json', PKG % 'bundle-evolve-task')
        w(old.plugins / 'bundles/evolve-task/cordis.patch.yml', '[]\n')
        with self.assertRaises(AeError) as c:
            init_process('unit-old', 'deepseek/a', 'deepseek/b')
        self.assertIn('bundles/evolve-task: `bundles/` holds the step proposers\' strategy', str(c.exception))
        bad = Process('unit-bad')
        w(bad.plugins / 'pubmed/skills/x/SKILL.md', 'no header')
        with self.assertRaises(AeError):
            init_process('unit-bad', 'deepseek/a', 'deepseek/b')

    def test_update_static_keeps_what_was_built(self):
        """r2's D39: update_static brings a static plugin up to the template and keeps what its git ignores."""
        p = Process('unit-static')
        raw_root(p.raw, {'some-key': {'the_key': ('0123456789abcdef0123', 0o600)}})
        init_process('unit-static', 'deepseek/a', 'deepseek/b')
        cn = p.static / 'clinical-norms'
        self.assertTrue((cn / 'bin/norms').is_file() and (cn / '.gitignore').is_file())
        w(cn / 'norms.sqlite', 'the built index')
        w(cn / 'norms.json', '{}')
        w(cn / 'stray.txt', 'not the template\'s')
        update_static(p)
        self.assertEqual((cn / 'norms.sqlite').read_text(), 'the built index')
        self.assertTrue((cn / 'norms.json').is_file())
        self.assertFalse((cn / 'stray.txt').exists())                     # (what the template does not have goes)
        self.assertFalse(gitx.dirty(cn))

    def test_the_large_directories_may_be_links(self):
        p = Process('unit-large')
        far = TMP / 'far'                           # where a host keeps its processes' large files
        w(far / 'datasets/bench/data.csv', 'kept')
        raw_root(far / 'raw', {'some-key': {'the_key': ('0123456789abcdef0123', 0o600)}})
        w(p.dir / 'blobs-store' / ('a' * 64 + '.bin'), 'kept')
        p.plugins.mkdir(parents=True)
        (p.dir / 'raw_resources').symlink_to(far / 'raw')
        (p.dir / 'datasets').symlink_to(far / 'datasets')
        p.blobs.symlink_to('../blobs-store')
        self.assertEqual(p.large_dirs(), {'raw_resources': {'link': str(far / 'raw'), 'mount': None, 'there': True},
                                          'datasets': {'link': str(far / 'datasets'), 'mount': None, 'there': True},
                                          'plugins/blobs': {'link': '../blobs-store', 'mount': None, 'there': True}})
        self.assertEqual(p.large_problems(), [])
        init_process('unit-large', 'deepseek/a', 'deepseek/b')
        self.assertTrue(p.blobs.is_symlink() and (p.dir / 'datasets').is_symlink() and p.raw.is_symlink())
        self.assertEqual((p.blobs / ('a' * 64 + '.bin')).read_text(), 'kept')
        self.assertEqual((far / 'datasets/bench/data.csv').read_text(), 'kept')
        self.assertEqual(rawres.ids(p.raw), ['some-key'])
        self.assertTrue((far / 'raw/index.json').is_file())                 # what init adds goes where the link leads
        self.assertIn('/blobs', (p.plugins / '.gitignore').read_text().split('\n'))
        self.assertEqual(gitx.git(p.plugins, 'status', '--porcelain').strip(), '')           # the link is not the repository's
        self.assertEqual(gitx.git(p.plugins, 'ls-files', '--', 'blobs'), '')
        self.assertIn('raw_resources -> ', p.large_line())
        # where a box that shows the repository itself has the store: where the repository's blobs/ leads
        self.assertEqual(p.blobs_in_box(), '/blobs-store')
        for link, place in (('/mount/blobs/albicocca_blobs', '/mount/blobs/albicocca_blobs'), ('/data/x/../blobs', '/data/blobs')):
            p.blobs.unlink(), p.blobs.symlink_to(link)
            self.assertEqual(p.blobs_in_box(), place)
        for link in ('/usr/lib/auto-evolving/blobs', '/root/blobs', '/tmp/blobs', 'other', '/'):
            p.blobs.unlink(), p.blobs.symlink_to(link)
            with self.assertRaises(AeError, msg=link):
                p.blobs_in_box()
        p.blobs.unlink(), p.blobs.mkdir()
        self.assertEqual(p.blobs_in_box(), '/plugins/blobs')
        self.assertEqual(p.large_dirs()['plugins/blobs'], {'link': None, 'mount': None, 'there': True})
        # a link that leads nowhere (the disk is not mounted): nothing is initialized, no run starts
        shutil.rmtree(far / 'datasets')
        self.assertIn('no directory is there', '\n'.join(p.large_problems()))
        self.assertIn('datasets -> ' + str(far / 'datasets') + ' (not there)', p.large_line())
        q = Process('unit-large-2')
        q.dir.mkdir(parents=True)
        (q.dir / 'raw_resources').symlink_to(TMP / 'nowhere')
        with self.assertRaises(AeError):
            init_process('unit-large-2', 'deepseek/a', 'deepseek/b')
        self.assertFalse((q.dir / 'configs.json').exists() or (TMP / 'nowhere').exists())
        self.assertTrue(mount_of('/proc'))
        self.assertIsNone(mount_of(p.dir))

    def test_only_what_a_step_brought_in_leaves_the_blob_store(self):
        p = Process('unit-blobs')
        init_process('unit-blobs', 'deepseek/a', 'deepseek/b')
        c0 = p.frontier()
        name = {k: (c * 64) + ext for k, c, ext in (('A', 'a', '.csv'), ('B1', 'b', '.sqlite'), ('B2', 'c', '.sqlite'), ('D', 'd', '.tar.zst'),
                                                     ('E', 'e', '.bin'), ('F', 'f', '.d'), ('O', '0', '.bin'))}
        for k, n in name.items():
            w(p.blobs / n / 'x', k) if n.endswith('.d') else w(p.blobs / n, k)
        w(p.blobs / f'.{name["E"]}.tmp', 'half a copy')          # of a blob a step was bringing in
        w(p.blobs / f'.{name["O"]}.tmp', 'not this step\'s')
        w(p.blobs / 'README.txt', 'no blob')

        def link(path: str, blob: str) -> None:
            f = p.plugins / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.unlink(missing_ok=True)
            f.symlink_to('../' * (len(Path(path).parts) - 1) + f'blobs/{blob}')
        gitx.git(p.plugins, 'checkout', '-q', '-B', 'run-1_cycle-1', c0)
        link('data/assets/table.csv', name['A'])
        link('data/assets/index.sqlite', name['B1'])
        gitx.commit_all(p.plugins, 'step 1')
        link('data/assets/index.sqlite', name['B2'])             # the index rebuilt: B1 is linked by history only
        tip = gitx.commit_all(p.plugins, 'step 2')
        gitx.git(p.plugins, 'checkout', '-q', '-B', 'run-1_compare-2', c0)
        link('svc/back/api/service-image.tar.zst', name['D'])
        taken = gitx.commit_all(p.plugins, 'a step that is taken back')
        self.assertEqual(gitx.all_blob_links(p.plugins), {name['A'], name['B1'], name['B2'], name['D']})
        # a step brought in B1 (history links it), D (its commit links it), E (nothing links it) and F (nothing links it)
        brought = [name['B1'], name['D'], name['E'], name['F']]
        self.assertEqual([n for n, _ in p.drop_blobs(brought)], [f'.{name["E"]}.tmp', name['E'], name['F']])
        gitx.set_branch(p.plugins, 'run-1_compare-2', c0)        # the step's commit does not count any more
        gitx.checkout(p.plugins, 'run-1_compare-2')
        gitx.forget_unreachable(p.plugins)
        self.assertNotEqual(subprocess.run(['git', '-C', str(p.plugins), 'cat-file', '-e', taken], capture_output=True).returncode, 0)
        self.assertEqual(p.drop_blobs(brought), [(name['D'], 1)])
        # what the step did not bring in is never touched: the store may be another process's too
        self.assertEqual(sorted(f.name for f in p.blobs.iterdir()), sorted(
            [name['A'], name['B1'], name['B2'], name['O'], f'.{name["O"]}.tmp', 'README.txt']))
        w(p.blobs / name['F'] / 'x', 'F')
        link('new/assets/set', name['F'])                        # a plugin somebody is adding by hand, not committed yet
        w(p.plugins / 'new/package.json', PKG % 'new')
        self.assertEqual(p.drop_blobs([name['F'], 'not-a-blob-name', '../etc']), [])
        self.assertEqual(gitx.rev(p.plugins, 'refs/heads/run-1_cycle-1'), tip)
        shutil.rmtree(p.plugins / '.git')                        # a store whose repository cannot be read is left alone
        self.assertEqual(p.drop_blobs([name['A'], name['O']]), [])
        self.assertTrue((p.blobs / name['A']).exists() and (p.blobs / name['O']).exists())

    def test_blobs_and_run_checks(self):
        p = Process('unit-run')
        raw_root(p.raw, {'some-key': {'the_key': ('0123456789abcdef0123', 0o600)}})
        init_process('unit-run', 'deepseek/a', 'deepseek/b')
        f = w(TMP / 'newblob/data.csv', 'a,b\n1,2\n')
        name = aerules.blob_name(f)
        p.take_blob(f, name)
        self.assertEqual((p.blobs / name).read_text(), 'a,b\n1,2\n')
        with self.assertRaises(AeError):
            p.take_blob(f, 'f' * 64 + '.csv')
        d = new_task(p, 'evolve', 'a', 'one')
        v = new_task(p, 'validate', 'a', 'held')
        e = new_task(p, 'evaluate', 'a', 'two')
        args = dict(process_id='unit-run', run_id='run-1', evolve_tasks=['task_a_one'], validate_tasks=['task_a_held'],
                    evaluate_tasks=['task_a_two'], batch_size=1, cycle_steps=1)
        for change, why in (({'run_id': 'first'}, 'is not run-<i>'), ({'batch_size': 0}, 'batch size'), ({'evaluate_tasks': []}, 'evaluate tasks'),
                            ({'cycle_steps': 0}, 'cycle steps'), ({'evolve_tasks': ['task_a_two']}, 'is not an evolve task'),
                            ({'validate_tasks': []}, 'has validate tasks'), ({'validate_tasks': ['task_a_one']}, 'is not a validate task'),
                            ({'validate_tasks': ['task_a_held', 'task_a_held']}, 'name a task twice'),
                            ({'evaluate_tasks': ['task_a_none']}, 'is not a task'),
                            ({'evolve_tasks': [], 'validate_tasks': []}, 'only evaluates'), ({'concurrency': -1}, 'concurrency'),
                            ({'evolve_tasks': [], 'validate_tasks': [], 'cycle_steps': 0, 'finish': 'stop'}, 'only evaluates'),
                            ({'batch_size': 1025}, 'batch size is 1..1024'), ({'validate_repeats': 0}, 'at least 1'),
                            ({'finish': 'later'}, '--finish is one of cycle, now, stop'),
                            ({}, 'report_verification.sh does not exist')):
            with self.assertRaises(AeError) as c:
                Run(RunArgs(**{**args, **change}))._check()
            self.assertIn(why, str(c.exception), change)
        w(p.reproduce / 'run-1/verifications/report_verification.sh', '#!/bin/sh\n')
        with self.assertRaises(AeError) as c:
            Run(RunArgs(**args))._check()
        self.assertIn('select_validation.sh does not exist', str(c.exception))
        for name in ('select_validation.sh', 'compare_verification.sh'):
            w(p.reproduce / 'run-1/verifications' / name, '#!/bin/sh\n')
        Run(RunArgs(**args))._check()
        # a compare may have any task of the process, whatever it is kept as (r3 grills G18)
        Run(RunArgs(**{**args, 'evaluate_tasks': ['task_a_two', 'task_a_held', 'task_a_one']}))._check()
        with self.assertRaises(AeError):
            Run(RunArgs(**{**args, 'breaks': ['step-1:merge']}))._check()
        # --ckpt: a run without evolve tasks evaluates that checkpoint instead of the frontier; it names one of plugins/
        with self.assertRaises(AeError) as c:
            Run(RunArgs(**{**args, 'ckpt': 'run-0'}))._check()
        self.assertIn('--ckpt is of a run without evolve tasks', str(c.exception))
        only = {**args, 'evolve_tasks': [], 'validate_tasks': [], 'cycle_steps': 0}
        with self.assertRaises(AeError) as c:
            Run(RunArgs(**{**only, 'ckpt': 'no-such-branch'}))._check()
        self.assertIn('--ckpt no-such-branch: not a checkpoint of unit-run', str(c.exception))
        Run(RunArgs(**{**only, 'ckpt': 'run-0'}))._check()
        Run(RunArgs(**{**only, 'ckpt': gitx.rev(p.plugins, 'refs/heads/run-0')}))._check()
        Run(RunArgs(**only))._check()
        # --model-effort-task: of a run that evaluates a checkpoint and nothing else; a model an endpoint serves
        for change in ({**args, 'model_effort_task': 'deepseek/other,high'}, {**only, 'model_effort_task': 'deepseek/other,high'}):
            with self.assertRaises(AeError) as c:
                Run(RunArgs(**change))._check()
            self.assertIn('--model-effort-task is of a run that evaluates a checkpoint and nothing else', str(c.exception))
        with self.assertRaises(AeError) as c:
            Run(RunArgs(**{**only, 'ckpt': 'run-0', 'model_effort_task': 'nobody/other'}))._check()
        self.assertIn('no model endpoint serves nobody/other', str(c.exception))
        with self.assertRaises(AeError):
            Run(RunArgs(**{**only, 'ckpt': 'run-0', 'model_effort_task': 'other'}))._check()
        Run(RunArgs(**{**only, 'ckpt': 'run-0', 'model_effort_task': 'deepseek/other,high'}))._check()
        # the blobs the run's starting checkpoint links to must be in the store
        r = Run(RunArgs(**args))
        r.evo = None
        r._check_blobs()
        link = p.plugins / 'tables/assets/table.csv'
        link.parent.mkdir(parents=True)
        link.symlink_to('../../blobs/' + '9' * 64 + '.csv')
        gitx.commit_all(p.plugins, 'a link to a blob that was not brought over')
        gitx.set_branch(p.plugins, 'frontier', gitx.rev(p.plugins, 'HEAD'))
        with self.assertRaises(AeError) as c:
            r._check_blobs()
        self.assertIn('1 blob(s) that the run\'s starting checkpoint links to are not in', str(c.exception))
        w(p.blobs / ('9' * 64 + '.csv'), 'x')
        r._check_blobs()
        w(d / 'task.engine.yml', 'allow: [apt]\n')
        with self.assertRaises(AeError):
            Run(RunArgs(**args))._check()
        self.assertTrue(e.is_dir())
        # a task's verify_last reads raw resources: the run starts only when every one of them is usable
        w(d / 'task.engine.yml', 'verify_raw_resources: [some-key]\n')
        w(e / 'task.engine.yml', 'verify_raw_resources: [some-key]\n')
        Run(RunArgs(**args))._check()
        index = json.loads((p.raw / 'index.json').read_text())
        w(p.raw / 'index.json', json.dumps(index + [{'id': 'other-key', 'status': '不可用', 'get_idx': None, 'note': 'human 正在找'}]))
        for decl, why in (('[some-key, other-key]', 'other-key (not usable now; read by task_a_two)'),
                          ('[no-such-key]', 'no-such-key (not in raw_resources/index.json; read by task_a_two)')):
            w(e / 'task.engine.yml', f'verify_raw_resources: {decl}\n')
            with self.assertRaises(AeError) as c:
                Run(RunArgs(**args))._check()
            self.assertIn(why, str(c.exception))
        # a task's verify_last asks a judge: the run starts only when an endpoint of models.yml serves it
        w(e / 'task.engine.yml', 'judge: deepseek/deepseek-v4-pro,high\n')
        w(v / 'task.engine.yml', 'judge: openai/gpt-5.4,low\n')
        with self.assertRaises(AeError) as c:
            Run(RunArgs(**args))._check()
        self.assertIn('openai/gpt-5.4,low (asked by task_a_held): no model endpoint serves openai/gpt-5.4', str(c.exception))
        self.assertNotIn('deepseek-v4-pro', str(c.exception))
        w(v / 'task.engine.yml', 'judge: deepseek/deepseek-v4-pro\n')
        Run(RunArgs(**args))._check()


    def test_the_history_shows_what_a_session_delivered(self):
        """history.md's table of the tasks done in more than one step: the reward, and after a colon the `summary`
        of the task's verify_last/result.json, when it has one (ae/digest.py build_history)."""
        p = Process('unit-history')
        raw_root(p.raw, {'some-key': {'the_key': ('0123456789abcdef0123', 0o600)}})
        init_process('unit-history', 'deepseek/a', 'deepseek/b')
        evo = p.evolve_steps / 'run-1'
        tasks = ['task_a_one', 'task_a_two', 'task_a_three']
        results = {   # step -> one (environment_reward, summary or what result.json holds, infra error) a task
            1: [(0, 'G', None), (1, None, None), (1, 'C', None)],
            2: [(1, 'a\nvery long summary text', None), (0, 7, 'SERVER: 502'), (None, '', None)]}
        steps = []
        for j, res in results.items():
            entries = []
            for i, (r, said, infra) in enumerate(res, 1):
                result = {'environment_reward': r} if r is not None else {}
                if said is not None:
                    result['summary'] = said
                w(evo / f'step-{j}/task-{i}/verify_last/result.json', json.dumps(result))
                entries.append({'task': f'task-{i}', 'task_id': tasks[i - 1], 'dir': f'/runs-data/evolve-steps/run-1/step-{j}/task-{i}',
                                'environment_reward': r, 'infra_error': infra})
            write_json(evo / f'step-{j}/digest.json', {'tasks': entries, 'plugin_tools_offered': [], 'skills_available': {}})
            steps.append({'idx': str(j), 'cycle': 1, 'status': 'done', 'branch': 'run-1_cycle-1', 'commit_before': p.frontier(),
                          'commit_after': p.frontier(), 'tasks': tasks, 'batch': 1, 'reward': 0.5})
        # a step of the next cycle, with a task that is scored
        w(evo / 'step-3/task-1/verify_last/result.json', json.dumps({'environment_reward': 0.4375}))
        write_json(evo / 'step-3/digest.json', {'tasks': [{'task': 'task-1', 'task_id': 'task_a_one', 'environment_reward': 0.4375,
                                                           'dir': '/runs-data/evolve-steps/run-1/step-3/task-1'}],
                                                'plugin_tools_offered': [], 'skills_available': {}})
        steps.append({'idx': '3', 'cycle': 2, 'status': 'done', 'branch': 'run-1_cycle-2', 'commit_before': p.frontier(),
                      'commit_after': p.frontier(), 'tasks': tasks[:1], 'batch': 2, 'reward': 0.4375})
        write_json(evo / 'run-1-record-evolve.json', {'run_id': 'run-1', 'steps': steps})
        write_json(p.validate_steps / 'run-1/run-1-record-validate.json', {'run_id': 'run-1', 'cycles': [
            {'idx': 'cycle-0', 'validate': 'done'}, {'idx': 'cycle-1', 'validate': 'done', 'kept': 'A'}]})
        h = digest.build_history(p)
        self.assertEqual(h['batches'], [
            {'run': 'run-1', 'cycle': 1, 'steps': ['step-1', 'step-2'], 'tasks': {
                'task_a_one': ['0:G', '1:a very long summ'], 'task_a_two': ['1', 'x'], 'task_a_three': ['1:C', '0']},
             'moves': [{'from': 'step-1', 'to': 'step-2', 'rose': 1, 'fell': 1}]},
            {'run': 'run-1', 'cycle': 2, 'steps': ['step-3'], 'tasks': {'task_a_one': ['0.44']}, 'moves': []}])
        self.assertEqual([(c['cycle'], c['state'].split(':')[0]) for c in h['cycles']], [(1, 'dropped'), (2, 'not validated yet')])
        md = (p.evolve_steps / 'history.md').read_text()
        for line in ('- `task_a_one`: 0:G 1:a very long summ', '- `task_a_two`: 1 x', '- `task_a_three`: 1:C 0',
                     'it follows the reward after a colon', '- from step-1 to step-2: 1 task(s) rose, 1 fell',
                     'run-1 cycle 2 (step-3 .. step-3):', '- `task_a_one`: 0.44'):
            self.assertIn(line, md)
        # the digests stay as they were: the summary is the history's
        self.assertNotIn('summary', (evo / 'step-1/digest.json').read_text())
        # a step proposer's history: its own cycle's steps and nothing of another (written where its step shows it)
        own = digest.build_history(p, 'run-1', ['step-3'], TMP / 'own-history')
        self.assertNotIn('cycles', own)
        self.assertEqual([s['step'] for s in own['steps']], ['run-1/step-3'])
        text = (TMP / 'own-history/history.md').read_text()
        self.assertIn('- `task_a_one`: 0.44', text)
        for other in ('step-1', 'step-2', 'cycle', 'task_a_two', 'dropped'):
            self.assertNotIn(other, text)
        self.assertEqual(json.loads((p.evolve_steps / 'history.json').read_text())['batches'], h['batches'])    # (the whole one is as it was)

    def test_a_redo_goes_back_to_an_earlier_step(self):
        """--redo: which steps it takes, and what it removes (ae/run.py _redo, ae/step.py undo_step)."""
        p = Process('unit-redo')
        raw_root(p.raw, {'some-key': {'the_key': ('0123456789abcdef0123', 0o600)}})
        init_process('unit-redo', 'deepseek/a', 'deepseek/b')
        new_task(p, 'evolve', 'a', 'one')
        new_task(p, 'validate', 'a', 'held')
        new_task(p, 'evaluate', 'a', 'two')
        branch, evo = 'run-1_cycle-1', p.evolve_steps / 'run-1'
        gitx.set_branch(p.plugins, branch, p.frontier(), '')
        gitx.checkout(p.plugins, branch)
        commits, blobs = [p.frontier()], []

        def step(j: int, phases: tuple[str, ...] = ('tasks', 'propose')) -> dict:
            """Step j as a run leaves it: its directory, and with a propose phase its commit, which links to a blob."""
            d = evo / f'step-{j}'
            w(d / 'task-1/workdir/answer.txt', 'x')
            w(d / 'digest.json', '{}')
            state = {'run': 'run-1', 'step': str(j), 'kind': 'evolve', 'ckpt': commits[j - 1], 'tasks': [['task_a_one', 'h']],
                     'started_at': 't', 'phases': {}}
            rec = {'idx': str(j), 'cycle': 1, 'status': 'running', 'branch': branch, 'commit_before': commits[j - 1],
                   'tasks': ['task_a_one'], 'batch': 1}
            if 'tasks' in phases:
                state['phases']['tasks'] = {'results': [], 'reward': 1.0}
            if 'propose' in phases:
                f = w(TMP / f'redo/blob-{j}.csv', f'{j}\n')
                name = aerules.blob_name(f)
                p.take_blob(f, name)
                link = p.plugins / f'tables/assets/t{j}.csv'
                link.parent.mkdir(parents=True, exist_ok=True)
                link.symlink_to('../../blobs/' + name)
                commit = gitx.commit_all(p.plugins, f'step-{j}')
                commits[j:] = [commit]
                blobs[j - 1:] = [name]
                w(d / 'proposer/engine/output.txt', 'x')
                state['phases']['propose'] = {'result': {'status': 'committed', 'commit': commit}}
                state['blobs_taken'] = [name]
                rec.update({'status': 'done', 'commit_after': commit, 'reward': 1.0})
            if state['phases']:
                write_json(d / 'step.json', state)
            return rec

        def run_of(steps: list[dict], redo: list[str], cycles: list[dict] | None = None, **args) -> Run:
            r = Run(RunArgs(**{**dict(process_id='unit-redo', run_id='run-1', evolve_tasks=['task_a_one'],
                                      validate_tasks=['task_a_held'], evaluate_tasks=['task_a_two'], batch_size=1,
                                      cycle_steps=4, redo=redo), **args}))
            r.evo = {'run_id': 'run-1', 'steps': [dict(s) for s in steps]}
            r.val = {'run_id': 'run-1', 'cycles': cycles or []}
            r.ev = {'run_id': 'run-1', 'compares': []}
            return r

        steps = [step(1), step(2), step(3)]
        w(evo / 'step-3.unfinished-20261126T000000Z/task-1/x', 'x')
        self.assertEqual(gitx.rev(p.plugins, f'refs/heads/{branch}'), commits[3])
        # what is refused: a step the run has not come to; a step whose cycle is being validated; a step of an earlier cycle
        for redo, cycles, args, why in ((['step-4:propose'], None, {}, 'has not come to it'),
                                        (['step-2:propose'], [{'idx': 'cycle-1', 'status': 'running', 'b': commits[3]}], {},
                                         'the validation of cycle 1, which follows it, has begun'),
                                        (['step-1:propose'], None, {'cycle_steps': 2}, 'the validation of cycle 1, which follows it, has begun')):
            with self.assertRaises(AeError) as c:
                run_of(steps, redo, cycles, **args)._redo()
            self.assertIn(why, str(c.exception))
        with self.assertRaises(AeError):
            run_of([], ['step-1:tasks'])._redo()
        self.assertTrue((evo / 'step-3/proposer').is_dir() and gitx.rev(p.plugins, f'refs/heads/{branch}') == commits[3])
        self.assertIsNone(run_of(steps, [])._redo())                        # no --redo: nothing is done
        self.assertTrue((evo / 'step-3/proposer').is_dir())
        # of several, the earliest step: step-2's propose phase again, and step-3 counts no more
        r = run_of(steps, ['step-3:tasks', 'step-2:propose'])
        r._redo()
        self.assertEqual([(s['idx'], s['status']) for s in r.evo['steps']], [('1', 'done'), ('2', 'running')])
        self.assertEqual(r.evo['steps'][1], {'status': 'running', 'idx': '2', 'cycle': 1, 'branch': branch, 'commit_before': commits[1],
                                             'tasks': ['task_a_one'], 'batch': 1})
        self.assertFalse((evo / 'step-3').exists() or list(evo.glob('step-3.unfinished-*')) or (evo / 'step-2/proposer').exists())
        self.assertTrue((evo / 'step-2/task-1/workdir/answer.txt').is_file() and (evo / 'step-2/digest.json').is_file())
        state = read_json(evo / 'step-2/step.json')
        self.assertEqual((sorted(state['phases']), state['blobs_taken']), (['tasks'], []))
        self.assertEqual(gitx.rev(p.plugins, f'refs/heads/{branch}'), commits[1])
        self.assertEqual([gitx.rev(p.plugins, c) for c in commits[2:]], [None, None])   # the commits that count no more are gone
        self.assertEqual([(p.blobs / b).exists() for b in blobs], [True, False, False])
        self.assertFalse((p.plugins / 'tables/assets/t2.csv').is_symlink())
        on_disk = read_json(r.evaluate_path)['redos']
        self.assertEqual(len(on_disk), 1)
        self.assertEqual({k: on_disk[0][k] for k in ('redo', 'given', 'tip_before', 'tip_after')},
                         {'redo': 'step-2:propose', 'given': ['step-3:tasks', 'step-2:propose'], 'tip_before': commits[3],
                          'tip_after': commits[1]})
        self.assertEqual(on_disk[0]['step'], {'idx': '2', 'status': 'done', 'commit_before': commits[1], 'commit_after': commits[2], 'reward': 1.0})
        self.assertEqual([s['idx'] for s in on_disk[0]['undone_steps']], ['3'])
        self.assertEqual(sorted(on_disk[0]['blobs_removed']), sorted(blobs[1:]))
        self.assertNotIn('redos', read_json(r.evolve_path))                # the evolve record holds the steps that count
        self.assertEqual([s['idx'] for s in read_json(r.evolve_path)['steps']], ['1', '2'])
        # a step's tasks again: the step's directory goes, and the branch is where the step began
        r = run_of(r.evo['steps'], ['step-1:tasks'])
        r.ev = read_json(r.evaluate_path)
        r._redo()
        self.assertEqual(r.evo['steps'], [{'status': 'running', 'idx': '1', 'cycle': 1, 'branch': branch, 'commit_before': commits[0],
                                           'tasks': ['task_a_one'], 'batch': 1}])
        self.assertFalse((evo / 'step-1').exists() or (evo / 'step-2').exists() or (p.blobs / blobs[0]).exists())
        self.assertEqual(gitx.rev(p.plugins, f'refs/heads/{branch}'), commits[0])
        self.assertEqual([e['redo'] for e in read_json(r.evaluate_path)['redos']], ['step-2:propose', 'step-1:tasks'])
        # a propose phase asked for again of a step whose tasks have not ended: nothing to undo (it starts from its
        # beginning as a step that was killed does, and what it had begun is put aside then)
        steps = [step(1, phases=())]
        r = run_of(steps, ['step-1:propose'])
        r._redo()
        self.assertTrue((evo / 'step-1/task-1/workdir/answer.txt').is_file())
        self.assertEqual([(s['idx'], s['status']) for s in r.evo['steps']], [('1', 'running')])


class Cycles(unittest.TestCase):
    """A run with evolve tasks, from the validation of where it starts to its end (ae/run.py), with a step and an outer
    proposer that do nothing but what a test tells them: what is validated and what is not done again, which
    checkpoint a cycle leaves, where the next one starts, what a person is told, how a run ends."""
    REPORT = ('#!/bin/sh\n# a checkpoint\'s score is what its plugins say it is (scoreboard/score.txt; 0.5 without)\n'
              's=$(git -c safe.directory="*" -C "$AE_PROCESS_DIR/plugins" show "$1:scoreboard/score.txt" 2>/dev/null || echo 0.5)\n'
              'n=$(grep -c . "$AE_RESULTS" 2>/dev/null || echo 0)\n'
              'echo "{\\"scores\\": {\\"a\\": $s}, \\"set\\": \\"$AE_SET\\", \\"tree\\": \\"$AE_TREE\\", \\"rows\\": $n, '
              '\\"repeats\\": $AE_REPEATS, \\"tasks\\": \\"$AE_TASKS\\"}"\n')
    DECIDE = ('#!/bin/sh\n/usr/bin/python3 - "$1" "$2" <<\'PY\'\nimport json, sys\n'
              'a, b = (json.load(open(f))["scores"]["a"] for f in sys.argv[1:3])\nprint("%s" if b > a else "%s")\nPY\n')

    def setUp(self):
        import ae.run as run_module
        self.m = run_module
        self.pid = 'unit-' + '-'.join(self._testMethodName.split('_')[1:6])
        p = self.p = Process(self.pid)
        raw_root(p.raw, {'some-key': {'the_key': ('0123456789abcdef0123', 0o600)}})
        init_process(self.pid, 'deepseek/a', 'deepseek/b')
        for kind, name in (('evolve', 'one'), ('evolve', 'two'), ('validate', 'v1'), ('validate', 'v2'), ('evaluate', 'e1')):
            new_task(p, kind, 'a', name)
        d = p.reproduce / 'run-1/verifications'
        w(d / 'report_verification.sh', self.REPORT, 0o755)
        w(d / 'select_validation.sh', self.DECIDE % ('B', 'A'), 0o755)
        w(d / 'compare_verification.sh', self.DECIDE % ('+', '-'), 0o755)
        test = self
        test.steps, test.told, test.outers, test.step_models = [], [], [], []
        test.propose, test.outer = {}, {}       # step idx -> the score its proposer leaves; cycle -> what its outer writes

        class FakeStep:
            def __init__(self, proc, cluster, spec, breaks=None):
                self.p, self.s = proc, spec

            def run(self):
                s = self.s
                test.steps.append((s.kind, s.idx, s.ckpt, s.cycle, str(s.dir.relative_to(p.runs)) if s.dir else None,
                                   [t.task_id for t in s.tasks]))
                test.step_models.append(s.model)
                results = [{'task': f'task-{i}', 'task_id': t.task_id, 'task_hash': t.task_hash, 'environment_reward': 1,
                            'exit_code': 0, 'verify_exit_code': 0} for i, t in enumerate(s.tasks, 1)]
                res = {'idx': s.idx, 'status': 'done', 'tasks': [t.task_id for t in s.tasks], 'results': results, 'reward': 1.0}
                if s.kind != 'evolve':
                    return {**res, 'commit': s.ckpt}
                after = s.ckpt
                if s.idx in test.propose:           # its proposer commits: the checkpoint's score changes
                    gitx.checkout(p.plugins, s.branch)
                    w(p.plugins / 'scoreboard/score.txt', f'{test.propose[s.idx]}\n')
                    w(p.plugins / f'scoreboard/evolutions/run-1/step-{s.idx}/proposer.md', record(['scoreboard'], s.ckpt))
                    after = gitx.commit_all(p.plugins, f'step-{s.idx}')
                return {**res, 'branch': s.branch, 'commit_before': s.ckpt, 'commit_after': after,
                        'proposer': {'status': 'committed' if after != s.ckpt else 'no commit'}}

        class FakeOuter:
            def __init__(self, proc, cluster, spec):
                self.s = spec

            def run(self):
                s = self.s
                test.outers.append((s.cycle, s.ckpt, s.branch, s.facts['kept'], [x['step'] for x in s.facts['steps']]))
                if s.cycle not in test.outer:
                    return {'status': 'no commit', 'attempts': 1, 'commit': None}
                gitx.checkout(p.plugins, s.branch)
                w(p.plugins / aerules.STRATEGY_PROMPTS / '10-how-to-evolve.md', test.outer[s.cycle])
                return {'status': 'committed', 'attempts': 1, 'commit': gitx.commit_all(p.plugins, f'outer of cycle {s.cycle}')}

        class NoCluster:
            def __init__(self, *a):
                pass
            create = teardown = lambda self: None

        class NoLock:
            def __init__(self, what):
                pass
            __enter__ = lambda self: self
            __exit__ = lambda self, *exc: None

        self.saved = {n: getattr(run_module, n) for n in ('Step', 'Outer', 'Cluster', 'GlobalLock')}
        self.saved_send = run_module.notify.send
        run_module.Step, run_module.Outer, run_module.Cluster, run_module.GlobalLock = FakeStep, FakeOuter, NoCluster, NoLock
        run_module.notify.send = lambda raw, text, **kw: test.told.append(text)

    def tearDown(self):
        for n, v in self.saved.items():
            setattr(self.m, n, v)
        self.m.notify.send = self.saved_send

    def go(self, *breaks: str, finish: str = '', expect: str | None = None, **args) -> Run:
        """The run's command once more, with these breakpoints; `expect`: the breakpoint it stops at (None: it ends)."""
        r = Run(RunArgs(**{**dict(process_id=self.pid, run_id='run-1', evolve_tasks=['task_a_one', 'task_a_two'],
                                  validate_tasks=['task_a_v1', 'task_a_v2'], evaluate_tasks=['task_a_e1', 'task_a_v1', 'task_a_one'],
                                  batch_size=2, cycle_steps=2, validate_repeats=2, breaks=list(breaks), finish=finish), **args}))
        if expect is None:
            r.run()
        else:
            with self.assertRaises(Breakpoint) as c:
                r.run()
            self.assertEqual(c.exception.where, expect)
            self.assertEqual((read_json(r.evaluate_path)['status'], read_json(r.validate_path)['stopped_at']), ('stopped', expect))
        return r

    def test_a_run_from_its_start_to_its_compare(self):
        p = self.p
        a0 = p.frontier()
        tt = p.task_tree
        # cycle 0: the checkpoint the run starts from is validated, every validate task twice
        r = self.go('validate', expect='cycle-0:validate')
        self.assertEqual(self.steps, [('validate', 'v0-1', a0, 0, 'validate-steps/run-1/cycle-0/step-1', ['task_a_v1', 'task_a_v2']),
                                      ('validate', 'v0-2', a0, 0, 'validate-steps/run-1/cycle-0/step-2', ['task_a_v1', 'task_a_v2'])])
        rows = [json.loads(x) for x in p.validations.read_text().split('\n') if x]
        self.assertEqual([(x['tree'], x['ckpt'], x['task_id'], x['repeat'], x['dir'], x['environment_reward']) for x in rows], [
            (tt(a0), a0, t, rep, f'runs-data/validate-steps/run-1/cycle-0/step-{rep}/task-{i}', 1)
            for rep in (1, 2) for i, t in enumerate(('task_a_v1', 'task_a_v2'), 1)])
        c0 = r.val['cycles'][0]
        self.assertEqual({k: c0[k] for k in ('idx', 'a', 'kept', 'kept_commit', 'next', 'validate', 'scores')},
                         {'idx': 'cycle-0', 'a': a0, 'kept': 'A', 'kept_commit': a0, 'next': a0, 'validate': 'done', 'scores': {'a': 0.5}})
        self.assertEqual(self.told, [f'{self.pid} run-1 cycle-0 validate：起点 a 50.0；继续跑'])
        rep = read_json(p.validate_steps / f'run-1/reports/cycle-0-{a0[:12]}.json')
        self.assertEqual((rep['set'], rep['tree'], rep['repeats'], rep['tasks']), ('validate', tt(a0), 2, 'task_a_v1,task_a_v2'))
        # cycle 1: two steps on the same batch; the proposer of step 1 commits; then B is validated, and A is not done again
        self.propose['1'] = 0.6
        del self.steps[:]
        r = self.go('cycle-1:validate', expect='cycle-1:validate')
        b1 = gitx.rev(p.plugins, 'refs/heads/run-1_cycle-1')
        self.assertEqual([(k, i, c) for k, i, c, *_ in self.steps], [('evolve', '1', a0), ('evolve', '2', b1), ('validate', 'v1-1', b1),
                                                                      ('validate', 'v1-2', b1)])
        self.assertEqual([s[5] for s in self.steps[:2]], [['task_a_one', 'task_a_two']] * 2)        # the same batch
        self.assertEqual([(s['idx'], s['cycle'], s['batch'], s['commit_before'], s['commit_after']) for s in r.evo['steps']],
                         [('1', 1, 1, a0, b1), ('2', 1, 1, b1, b1)])
        c1 = r.val['cycles'][1]
        self.assertEqual({k: c1[k] for k in ('branch', 'a', 'b', 'kept', 'kept_commit', 'next', 'scores')},
                         {'branch': 'run-1_cycle-1', 'a': a0, 'b': b1, 'kept': 'B', 'kept_commit': b1, 'next': b1,
                          'scores': {'A': {'a': 0.5}, 'B': {'a': 0.6}}})
        self.assertNotIn('outer', c1)
        self.assertEqual(self.told[-1], f'{self.pid} run-1 cycle-1 validate：留 B；相对起点 a +10.0；继续跑')
        self.assertEqual(read_json(p.validate_steps / 'run-1/reports/cycle-1-select.json')['verdict'], 'B')
        # its outer proposer, on the next cycle's branch, which starts at what was kept; its commit is the first there
        self.outer[1] = '# Another way to work\n'
        r = self.go('outer', expect='cycle-1:outer')
        c = gitx.rev(p.plugins, 'refs/heads/run-1_cycle-2')
        self.assertEqual(self.outers, [(1, b1, 'run-1_cycle-2', 'B', ['step-1', 'step-2'])])
        self.assertEqual((r.val['cycles'][1]['outer'], r.val['cycles'][1]['next'], r.val['cycles'][1]['status']),
                         ({'status': 'committed', 'attempts': 1, 'commit': c, 'branch': 'run-1_cycle-2'}, c, 'done'))
        self.assertEqual((gitx.git(p.plugins, 'rev-parse', f'{c}^'), tt(c)), (b1, tt(b1)))      # the same checkpoint to a task session
        self.assertEqual(p.frontier(), a0)
        # cycle 2 starts at the outer proposer's commit; its change scores lower, so A is kept: its commits are left
        # behind, and A (the strategy's change with it) is where the next cycle starts. A is not validated again
        self.propose['3'] = 0.4
        del self.steps[:]
        r = self.go('cycle-2:validate', expect='cycle-2:validate')
        b2 = gitx.rev(p.plugins, 'refs/heads/run-1_cycle-2')
        self.assertEqual([(k, i, c_) for k, i, c_, *_ in self.steps], [('evolve', '3', c), ('evolve', '4', b2), ('validate', 'v2-1', b2),
                                                                       ('validate', 'v2-2', b2)])
        c2 = r.val['cycles'][2]
        self.assertEqual({k: c2[k] for k in ('a', 'b', 'kept', 'kept_commit', 'next', 'scores')},
                         {'a': c, 'b': b2, 'kept': 'A', 'kept_commit': c, 'next': c, 'scores': {'A': {'a': 0.6}, 'B': {'a': 0.4}}})
        self.assertEqual(self.told[-1], f'{self.pid} run-1 cycle-2 validate：留 A；相对起点 a +10.0；继续跑')
        md = (p.validate_steps / 'validation.md').read_text()
        for part in ('- cycle 0: the start', f'- cycle 1 (`run-1_cycle-1`): A `{a0[:12]}`: a 50.0; B `{b1[:12]}`: a 60.0; **B is kept**',
                     '**A is kept**', '| task | cycle-0 | cycle-1 B | cycle-2 B |', '| `task_a_v1` | 1 1 | 1 1 | 1 1 |'):
            self.assertIn(part, md)
        hist = (p.evolve_steps / 'history.md').read_text()
        self.assertIn('**kept: the next cycle started from its last checkpoint**', hist)
        # the person says: evaluate. The run stands after cycle 2's validation: what it kept is compared with the
        # frontier on the evaluate tasks (tasks of any kind), its outer proposer is not started, and the run ends
        del self.steps[:], self.outers[:]
        r = self.go(finish='cycle')
        self.assertEqual(self.outers, [])
        self.assertEqual([(k, i, c_, ts) for k, i, c_, _cy, _d, ts in self.steps],
                         [('evaluate', 'c1-1', a0, ['task_a_e1', 'task_a_v1']), ('evaluate', 'c1-2', a0, ['task_a_one']),
                          ('evaluate', 'c1-3', c, ['task_a_e1', 'task_a_v1']), ('evaluate', 'c1-4', c, ['task_a_one'])])
        self.assertEqual((r.ev['status'], r.ev['finish']['how'], r.ev['finish']['cycle'], r.ev['finish']['candidate']), ('done', 'cycle', 2, c))
        self.assertEqual((r.ev['compares'][0]['compare_result'], r.ev['compares'][0]['candidate'], p.frontier()), ('+', c, c))
        self.assertEqual(read_json(p.evaluate_steps / f'run-1/reports/c1-{c[:12]}.json')['set'], 'evaluate')
        self.assertEqual(read_json(r.validate_path)['status'], 'done')
        self.go()                                           # the run is done already: the same command does nothing
        self.assertEqual(len(self.steps), 4)

    def test_a_checkpoint_with_another_model(self):
        """A run that evaluates a checkpoint may name the model of its task sessions (r3 grills G66, D91). A result
        belongs to the model that gave it as well as to its checkpoint: what the process's own model left of a
        checkpoint is not another model's, and the other way round; a row says `model` where it is not the process's
        own. A run has one model."""
        p = self.p
        a0 = p.frontier()
        report = ('#!/bin/sh\necho "{\\"scores\\": {\\"a\\": 0.5}, \\"model\\": \\"$AE_MODEL\\"}"\n')
        rows = lambda: [json.loads(x) for x in p.evaluations.read_text().split('\n') if x]        # noqa: E731

        def go(run_id: str, **args) -> dict:
            w(p.reproduce / run_id / 'verifications/report_verification.sh', report, 0o755)
            del self.steps[:], self.step_models[:]
            return Run(RunArgs(**{**dict(process_id=self.pid, run_id=run_id, evolve_tasks=[], evaluate_tasks=['task_a_e1', 'task_a_v1'],
                                         batch_size=2, ckpt='frontier'), **args})).run()
        other = 'deepseek/other,high'
        # the process's own model: rows without `model`
        ev = go('run-2')
        self.assertEqual(([s[0] for s in self.steps], self.step_models), (['evaluate'], ['']))
        self.assertEqual([(r['ckpt'], r['task_id'], r['repeat'], 'model' in r) for r in rows()],
                         [(a0, 'task_a_e1', 1, False), (a0, 'task_a_v1', 1, False)])
        self.assertNotIn('model_effort_task', ev)
        self.assertEqual(ev['compares'][0]['report'][a0]['model'], '')
        # another model, the same checkpoint: what the process's model left is not its results, both tasks are run
        ev = go('run-3', model_effort_task='deepseek/other , high')
        self.assertEqual(([s[5] for s in self.steps], self.step_models), ([['task_a_e1', 'task_a_v1']], [other]))
        self.assertEqual([(r['task_id'], r['repeat'], r.get('model')) for r in rows()[2:]],
                         [('task_a_e1', 1, other), ('task_a_v1', 1, other)])
        self.assertEqual((ev['model_effort_task'], read_json(p.evaluate_steps / 'run-3/run.json')['model_effort_task']), (other, other))
        self.assertEqual(ev['compares'][0]['report'][a0]['model'], other)
        self.assertEqual(p.frontier(), a0)
        # a run has one model: the same run id with another one, or with the process's, is refused
        for change in ({'model_effort_task': 'deepseek/other,low'}, {}):
            with self.assertRaises(AeError) as c:
                go('run-3', **change)
            self.assertIn('run.json has another --model-effort-task (deepseek/other,high)', str(c.exception))
        with self.assertRaises(AeError) as c:
            go('run-2', model_effort_task=other)
        self.assertIn('run.json has another --model-effort-task (none: the model of the process)', str(c.exception))
        # a second repeat with that model: its own first results count, the process's model's do not
        go('run-4', model_effort_task=other, evaluate_repeats=2)
        self.assertEqual(([s[5] for s in self.steps], self.step_models), ([['task_a_e1', 'task_a_v1']], [other]))
        self.assertEqual([(r['task_id'], r['repeat'], r.get('model')) for r in rows()[4:]],
                         [('task_a_e1', 2, other), ('task_a_v1', 2, other)])
        # another effort is another model: nothing of `other,high` is its result
        go('run-5', model_effort_task='deepseek/other,low')
        self.assertEqual((len(self.steps), self.step_models, [r.get('model') for r in rows()[6:]]),
                         (1, ['deepseek/other,low'], ['deepseek/other,low'] * 2))
        # the process's own model again: the other models' results are not its results (a second repeat is run), and
        # naming the process's own model is naming none
        go('run-6', evaluate_repeats=2)
        self.assertEqual((len(self.steps), [(r['repeat'], 'model' in r) for r in rows()[8:]]), (1, [(2, False), (2, False)]))
        ev = go('run-7', model_effort_task='deepseek/a', evaluate_repeats=2)
        self.assertEqual((self.steps, len(rows())), ([], 10))
        self.assertNotIn('model_effort_task', ev)
        self.assertNotIn('model_effort_task', read_json(p.evaluate_steps / 'run-7/run.json'))

    def test_judges_that_are_others_than_before(self):
        """A validation result is kept under what the session saw and under who judged it (r3 grills G51). When the
        judge a validate task names comes to be served under another name, the checkpoint a cycle began at has no
        result under that judge: it is validated again, then B, and the two are compared under the same judge. What
        the judge before gave stays where it is."""
        p = self.p
        served = lambda decl: models_yml(TMP / f'models-{self.pid}.yml', [                      # noqa: E731
            {'id': 'x', 'provider': 'deepseek', 'api_key': 'key-of-the-tests-endpoint'},
            {'id': 'relay', 'provider': 'openai', 'base_url': 'https://relay.example/v1', 'models': [decl], 'api_key': 'relay-key'}])
        os.environ['AE_MODELS'] = str(served({'id': 'gpt-5.5'}))
        self.addCleanup(os.environ.pop, 'AE_MODELS', None)
        w(p.task_path('task_a_v1')[1] / 'task.engine.yml', 'judge: openai/gpt-5.5,medium\n')
        a0, tt = p.frontier(), p.task_tree
        rows = lambda: [json.loads(x) for x in p.validations.read_text().split('\n') if x]        # noqa: E731
        # cycles 0 and 1 under the judge the task names: a result's key is the task tree alone
        self.propose['1'] = 0.6
        r = self.go('cycle-1:validate', expect='cycle-1:validate')
        b1 = gitx.rev(p.plugins, 'refs/heads/run-1_cycle-1')
        self.assertEqual({x['tree'] for x in rows()}, {tt(a0), tt(b1)})
        self.assertNotIn('judges', r.val)
        # from here on the judge is served under another name, asked with another effort
        served({'id': 'gpt-5.5', 'served_as': 'flash', 'efforts': {'medium': 'high'}})
        key = models.judges_key(['openai/gpt-5.5,medium'])
        self.assertTrue(key)
        self.propose['3'] = 0.7
        del self.steps[:]
        r = self.go('cycle-2:validate', expect='cycle-2:validate')
        b2 = gitx.rev(p.plugins, 'refs/heads/run-1_cycle-2')
        self.assertEqual([(k, i, c) for k, i, c, *_ in self.steps],
                         [('evolve', '3', b1), ('evolve', '4', b2), ('validate', 'v2-1', b1), ('validate', 'v2-2', b1),
                          ('validate', 'v2-3', b2), ('validate', 'v2-4', b2)])           # A again, then B
        c2 = r.val['cycles'][2]
        self.assertEqual((c2['a'], c2['a_tree'], c2['b_tree'], c2['kept']), (b1, tt(b1) + key, tt(b2) + key, 'B'))
        self.assertEqual(r.val['judges'], {key: {'openai/gpt-5.5,medium': 'flash,high'}})
        self.assertEqual(read_json(r.validate_path)['judges'], r.val['judges'])
        count = lambda tree: sum(1 for x in rows() if x['tree'] == tree)                         # noqa: E731
        self.assertEqual((count(tt(a0)), count(tt(b1)), count(tt(b1) + key), count(tt(b2) + key)), (4, 4, 4, 4))
        self.assertEqual([read_json(p.validate_steps / f'run-1/reports/cycle-2-{s}-{c[:12]}.json')['tree'] for s, c in (('A', b1), ('B', b2))],
                         [tt(b1) + key, tt(b2) + key])
        self.assertIn('| task | cycle-0 | cycle-1 B | cycle-2 A | cycle-2 B |', (p.validate_steps / 'validation.md').read_text())
        # cycle 3 under the same judge: where it began (B of cycle 2) has its results, and is not done again
        self.propose['5'] = 0.8
        del self.steps[:]
        r = self.go('cycle-3:validate', expect='cycle-3:validate')
        b3 = gitx.rev(p.plugins, 'refs/heads/run-1_cycle-3')
        self.assertEqual([(k, i, c) for k, i, c, *_ in self.steps if k == 'validate'], [('validate', 'v3-1', b3), ('validate', 'v3-2', b3)])
        self.assertEqual(count(tt(b2) + key), 4)
        self.assertIn('| task | cycle-0 | cycle-1 B | cycle-2 A | cycle-2 B | cycle-3 B |', (p.validate_steps / 'validation.md').read_text())

    def test_how_else_a_run_ends(self):
        p = self.p
        a0 = p.frontier()
        # nothing validated yet: there is nothing to compare; `stop` ends the run as it stands
        with self.assertRaises(AeError) as c:
            self.go(finish='now')
        self.assertIn('has validated nothing yet', str(c.exception))
        self.go('cycle-0:validate', expect='cycle-0:validate')
        # between two cycles `cycle` compares at once: what cycle 0 kept is the frontier itself, so nothing is evaluated
        del self.steps[:]
        r = self.go(finish='cycle')
        self.assertEqual((self.steps, r.ev['compares'][0]['compare_result'], r.ev['status'], p.frontier()), ([], '=', 'done', a0))

    def test_a_cycle_that_is_left_and_a_run_that_is_stopped(self):
        p = self.p
        a0 = p.frontier()
        self.propose['1'] = 0.7
        self.go('step-1:propose', expect='step-1:propose')
        b = gitx.rev(p.plugins, 'refs/heads/run-1_cycle-1')
        self.assertNotEqual(b, a0)
        # `now`: the cycle the run stands in is left as it is; what the last validation kept (the start) is compared
        del self.steps[:]
        r = self.go(finish='now')
        self.assertEqual((self.steps, r.ev['compares'][0]['compare_result'], r.ev['finish']['cycle']), ([], '=', 0))
        self.assertEqual((gitx.rev(p.plugins, 'refs/heads/run-1_cycle-1'), p.frontier(), r.ev['status']), (b, a0, 'done'))
        self.assertEqual([s['idx'] for s in r.evo['steps']], ['1'])

    def test_a_cycle_whose_steps_change_nothing_and_a_run_that_stops(self):
        p = self.p
        a0 = p.frontier()
        # no proposer commits: B is A, nothing is validated again, A is kept; the outer proposer leaves the strategy
        r = self.go('cycle-1:outer', expect='cycle-1:outer')
        self.assertEqual([k for k, *_ in self.steps], ['validate', 'validate', 'evolve', 'evolve'])
        c1 = r.val['cycles'][1]
        self.assertEqual((c1['a'], c1['b'], c1['kept'], c1['outer']['status'], c1['next']), (a0, a0, 'A', 'no commit', a0))
        self.assertEqual(gitx.rev(p.plugins, 'refs/heads/run-1_cycle-2'), a0)
        # `cycle` while a cycle is under way: the run goes on to that cycle's validation, then compares, with no outer
        self.propose['3'] = 0.9
        self.go('step-3:propose', expect='step-3:propose')
        del self.steps[:], self.outers[:]
        r = self.go(finish='cycle')
        b2 = gitx.rev(p.plugins, 'refs/heads/run-1_cycle-2')
        self.assertEqual([(k, i) for k, i, *_ in self.steps][:3], [('evolve', '4'), ('validate', 'v2-1'), ('validate', 'v2-2')])
        self.assertEqual((self.outers, r.val['cycles'][2]['kept'], r.ev['finish']['candidate'], r.ev['compares'][0]['compare_result'], p.frontier()),
                         ([], 'B', b2, '+', b2))
        # another run of the process, stopped by the person after its first cycle: no compare, the frontier stays
        d = p.reproduce / 'run-2/verifications'
        for f in (p.reproduce / 'run-1/verifications').iterdir():
            w(d / f.name, f.read_text(), 0o755)
        self.go('cycle-1:validate', expect='cycle-1:validate', run_id='run-2')
        r = self.go(finish='stop', run_id='run-2')
        self.assertEqual((r.ev['status'], r.ev['finish']['how'], r.ev['compares'], p.frontier()), ('done', 'stop', [], b2))
        # a run that goes on is given the same arguments; a breakpoint and how it ends are none of them
        with self.assertRaises(AeError) as c:
            self.go(run_id='run-2', cycle_steps=3)
        self.assertIn('has other arguments', str(c.exception))


class Gates(unittest.TestCase):
    """The two proposers' commits at the gate, as far as the gate goes without a cluster (ae/gate.py)."""

    def setUp(self):
        self.pid = 'unit-' + '-'.join(self._testMethodName.split('_')[1:6])
        p = self.p = Process(self.pid)
        raw_root(p.raw, {'some-key': {'the_key': ('0123456789abcdef0123', 0o600)}})
        plugin(p.plugins, 'pubmed')
        init_process(self.pid, 'deepseek/a', 'deepseek/b')
        self.base = p.frontier()
        self.cluster = type('C', (), {'dir': TMP / f'cluster-{self.pid}', 'static_dir': TMP / 'no-statics'})()
        self.saved = (gate.strategy_problems, gate.compose_problems)
        self.rendered = []
        gate.strategy_problems = lambda cluster, tree: self.rendered.append(str(tree)) or []
        gate.compose_problems = lambda cluster, tree: []

    def tearDown(self):
        gate.strategy_problems, gate.compose_problems = self.saved

    def commit(self, files: dict[str, str | None], on: str | None = None) -> str:
        if on:
            gitx.git(self.p.plugins, 'checkout', '-q', '-f', on)
        for path, text in files.items():
            if text is None:
                (self.p.plugins / path).unlink()
            else:
                w(self.p.plugins / path, text)
        return gitx.commit_all(self.p.plugins, 'change')

    def test_the_outer_proposers_commit_at_the_gate(self):
        p, s, rc = self.p, aerules.PROPOSER_BUNDLE, 'run-1/cycle-1'
        rec = f'{s}/evolutions/{rc}/outer.md'
        prompt = f'{s}/prompts/10-how-to-evolve.md'
        text = (p.plugins / prompt).read_text()
        why = record(['bundle-evolve-proposer'], self.base).replace('evidences: r', 'evidences: step-1 and step-2: {}')
        w(p.task_dir('validate') / 'chat/val-1/task/TASK.md', 'A person writes that the cough has lasted three weeks and the fever comes at night.\n')
        w(p.task_dir('evolve') / 'chat/task-1/task/TASK.md', 'A person writes about a headache that started yesterday morning at work.\n')
        check = lambda tip: gate.check_outer(p, self.cluster, self.base, tip, rc)       # noqa: E731
        good = self.commit({prompt: text + '\nAct on a cause that many sessions share.\n', rec: why.format('changes made for one task')})
        self.assertEqual(check(good), [])
        self.assertEqual(len(self.rendered), 1)             # its prompt files were rendered, last of all
        # a plugin is not the outer proposer's to change
        other = self.commit({prompt: text + '\nx\n', rec: why.format('y'), 'pubmed/README.md': 'mine now\n'}, on=self.base)
        self.assertTrue(any('pubmed/README.md: not yours to change' in x for x in check(other)))
        # nothing of a validation task: a passage, a name, the kind of task, where the tasks come from
        leak = self.commit({prompt: text + '\nWhen the cough has lasted three weeks and the fever comes at night, look it up.\n',
                            rec: why.format('y')}, on=self.base)
        self.assertIn('the strategy repeats a passage of a validation task', check(leak)[0])
        named = self.commit({prompt: text + '\nx\n', rec: why.format('as task_chat_val-1 shows')}, on=self.base)
        self.assertIn('your record names validation task(s): task_chat_val-1', check(named)[0])
        kind = self.commit({prompt: text + '\nFor a chat task, be brief.\n', rec: why.format('y')}, on=self.base)
        self.assertIn('names kind(s) of task (chat)', check(kind)[0])
        evolve = self.commit({prompt: text + '\nx\n', rec: why.format('task_chat_task-1 in step-2, a headache that started yesterday morning at work')},
                             on=self.base)
        self.assertEqual(check(evolve), [])                 # what an evolve task holds is evidence, not a leak
        w(p.reproduce / 'run-1/verifications/forbidden_terms.txt', '# what names the sources\nSomeBench\n\n')
        source = self.commit({prompt: text + '\nAs in somebench.\n', rec: why.format('y')}, on=self.base)
        self.assertIn('names where tasks come from (SomeBench)', check(source)[0])
        self.assertEqual(gate.forbidden_terms(p, 'run-1'), ['SomeBench'])
        self.assertEqual(gate.forbidden_terms(p, 'run-9'), [])
        # a key; no prompt file left; two commits; an earlier record edited
        key = self.commit({prompt: text + '\nkey-of-the-tests-endpoint\n', rec: why.format('y')}, on=self.base)
        self.assertIn('holds the key of the model endpoint x', check(key)[0])
        none = self.commit({prompt: None, f'{s}/prompts/20-how-to-build.md': None, rec: why.format('y')}, on=self.base)
        self.assertTrue(any('no prompt file' in x for x in check(none)))
        two = self.commit({prompt: text + '\nmore\n'}, on=good)
        self.assertIn('2 commits on top of', check(two)[0])
        later = gate.check_outer(p, self.cluster, good, self.commit(
            {prompt: text + '\nz\n', rec: why.format('rewritten'), f'{s}/evolutions/run-1/cycle-2/outer.md': why.format('y').replace(self.base, good)},
            on=good), 'run-1/cycle-2')
        self.assertTrue(any('was edited: evolution records are never changed' in x for x in later))

    def test_a_step_proposers_commit_at_the_gate(self):
        p = self.p
        ok = self.commit({'pubmed/README.md': 'more\n', 'pubmed/evolutions/run-1/step-1/proposer.md': record(['pubmed'], self.base)})
        self.assertEqual(gate.check(p, self.cluster, self.base, ok, 'run-1/step-1'), [])
        # bundles/ is not a step proposer's: neither the strategy, nor a bundle of its own
        mine = self.commit({'pubmed/README.md': 'more\n', 'pubmed/evolutions/run-1/step-1/proposer.md': record(['bundle-evolve-proposer', 'pubmed'], self.base),
                            f'{aerules.STRATEGY_PROMPTS}/10-how-to-evolve.md': 'my own way\n',
                            f'{aerules.PROPOSER_BUNDLE}/evolutions/run-1/step-1/proposer.md': record(['bundle-evolve-proposer', 'pubmed'], self.base)},
                           on=self.base)
        got = gate.check(p, self.cluster, self.base, mine, 'run-1/step-1')
        self.assertTrue(any('`bundles/` is not yours to change' in x for x in got), got)
        new = self.commit({'bundles/evolve-task/package.json': PKG % 'bundle-evolve-task', 'bundles/evolve-task/cordis.patch.yml': '[]\n',
                           'bundles/evolve-task/evolutions/run-1/step-1/proposer.md': record(['bundle-evolve-task'], self.base)}, on=self.base)
        got = gate.check(p, self.cluster, self.base, new, 'run-1/step-1')
        self.assertTrue(any('holds the step proposers\' strategy' in x for x in got) and any('not yours to change' in x for x in got), got)

    def test_what_a_step_is_and_sees(self):
        """A step's directory by its kind; the steps of a step proposer's own cycle; what the outer proposer is told
        of the cycle it comes after."""
        from ae.step import Outer, OuterSpec, Step, StepSpec
        p = self.p
        st = Step(p, None, StepSpec(run_id='run-2', idx='8', kind='evolve', ckpt='c', tasks=[], branch='run-2_cycle-3', cycle=3, cycle_steps=3))
        self.assertEqual((st.dir, st.evolve, st.told), (p.evolve_steps / 'run-2/step-8', True, {'AE_STEP_KIND': 'evolve'}))
        self.assertEqual(st.cycle_steps(), ['step-7', 'step-8'])
        self.assertEqual([st._hidden(x) for x in ('pubmed/evolutions/run-2/step-7/proposer.md', 'pubmed/evolutions/run-2/step-6/proposer.md',
                                                 'pubmed/evolutions/run-2/step-9/proposer.md', 'bundles/evolve-proposer/prompts/a.md')],
                         [False, True, True, True])
        st.c = type('C', (), {'static_dir': TMP / 's'})()
        binds = {inside: (host, mode) for host, inside, mode in st._proposer_binds(st.dir / 'proposer')}
        self.assertEqual(binds['/plugins'], (str(st.dir / 'proposer/view'), 'ro'))
        self.assertEqual(binds['/opt/ae-strategy'], (str(st.dir / 'proposer/strategy'), 'ro'))
        self.assertEqual(binds['/runs-data/evolve-steps/history.md'], (str(st.dir / 'proposer/engine/history.md'), 'ro'))
        self.assertEqual(sorted(k for k in binds if k.startswith('/runs-data/evolve-steps/run-2/step-') and k.count('/') == 4),
                         ['/runs-data/evolve-steps/run-2/step-7', '/runs-data/evolve-steps/run-2/step-8'])
        # nothing of another cycle, of a validation or of the repository itself is in a step proposer's view
        self.assertFalse(any(x in host or x in inside for inside, (host, _m) in binds.items()
                             for x in ('validate', 'evaluate', str(p.plugins) + '\'')), binds)
        self.assertNotIn('/runs-data/evolve-steps', binds)
        self.assertNotIn(str(p.plugins), [host for host, _m in binds.values()])
        v = Step(p, None, StepSpec(run_id='run-2', idx='v3-1', kind='validate', ckpt='c', tasks=[], cycle=3,
                                   dir=p.validate_steps / 'run-2/cycle-3/step-1'))
        self.assertEqual((v.dir, v.evolve, v.told, v.inside(v.dir / 'task-1')),
                         (p.validate_steps / 'run-2/cycle-3/step-1', False, {'AE_STEP_KIND': 'evaluate'},
                          '/runs-data/validate-steps/run-2/cycle-3/step-1/task-1'))
        e = Step(p, None, StepSpec(run_id='run-2', idx='c1-2', kind='evaluate', ckpt='c', tasks=[]))
        # the model of a step's task sessions: the process's, or the one its run was given for them (r3 grills D91)
        own, given = e.model_of_tasks(), Step(p, None, StepSpec(run_id='run-2', idx='c1-3', kind='evaluate', ckpt='c', tasks=[],
                                                                model='deepseek/other,low')).model_of_tasks()
        self.assertEqual((own.spec, given.spec, given.key_env, bool(given.key)),
                         (p.configs['model_effort_task'], 'deepseek/other,low', own.key_env, True))
        self.assertEqual(e.dir, p.evaluate_steps / 'run-2/step-c1-2')
        facts = {'cycle_branch': 'run-2_cycle-3', 'a': 'a' * 40, 'b': 'b' * 40, 'kept': 'A',
                 'steps': [{'step': 'step-7', 'reward': 0.5, 'commit': 'c' * 40}, {'step': 'step-8', 'reward': 0.5625, 'commit': None}],
                 'scores': {'A': {'mcq': 0.5, 'chat': 0.4}, 'B': {'mcq': 0.49, 'chat': 0.41}}, 'start_scores': {'mcq': 0.48, 'chat': 0.4}}
        o = Outer(p, type('C', (), {'static_dir': TMP / 's'})(), OuterSpec(run_id='run-2', cycle=3, ckpt='a' * 40, branch='run-2_cycle-4',
                                                                          cycle_steps=3, dir=p.validate_steps / 'run-2/cycle-3/outer', facts=facts))
        f = o._outer_facts(1, None)
        self.assertEqual((f['cycle'], f['branch'], f['commit_before'], f['record'], f['workdir']),
                         ('3', 'run-2_cycle-4', 'a' * 40, 'evolutions/run-2/cycle-3/outer.md', '/runs-data/validate-steps/run-2/cycle-3/outer/workdir'))
        for part in ('Cycle 3 of run-2 had the step(s) `step-7` (reward 0.5000; commit `cccccccccccc`), `step-8` (reward 0.5625; no commit)',
                     'on the branch `run-2_cycle-3`: from `aaaaaaaaaaaa` (A) to `bbbbbbbbbbbb` (B).',
                     'A: mcq 50.0, chat 40.0. B: mcq 49.0, chat 41.0. The checkpoint the run started from: mcq 48.0, chat 40.0.',
                     'A was kept: this cycle\'s commits were dropped', 'The next cycle starts from `aaaaaaaaaaaa`, on the branch `run-2_cycle-4`'):
            self.assertIn(part, f['cycle_facts'])
        outer_binds = {inside: mode for _host, inside, mode in o._outer_binds()}
        self.assertEqual(sorted(k for k in outer_binds if k.startswith(('/tasks', '/runs-data/evolve', '/runs-data/validate-steps')) and k.count('/') <= 2),
                         ['/runs-data/evolve-steps', '/runs-data/validate-steps', '/tasks/evolve-tasks', '/tasks/validate-tasks'])
        self.assertFalse(any('evaluate' in k or 'raw_resources' in k for k in outer_binds))


class Prompts(unittest.TestCase):
    """The session plugin's templates, rendered by its own code (node)."""
    FACTS_TASK = {'user': 'task-5', 'workdir': '/runs-data/evolve-steps/run-1/step-2/task-5/workdir',
                  'dsh_home': '/runs-data/evolve-steps/run-1/step-2/task-5/dsh_home', 'task_file': '/task/TASK.md',
                  'allow': ['curl'], 'native_tools': ['shell', 'files'], 'services': [{'name': 'calc_mcp', 'plugin': 'calc'}],
                  'task_services': ['shop']}
    FACTS_PROPOSER = {'user': 'proposer', 'process': 'p', 'run': 'run-1', 'step': 'step-2', 'branch': 'run-1_cycle-1',
                      'commit_before': 'c0ffee', 'workdir': '/runs-data/evolve-steps/run-1/step-2/proposer/workdir',
                      'dsh_home': '/d', 'requests': '/runs-data/evolve-steps/run-1/step-2/proposer/requests',
                      'step_dir': '/runs-data/evolve-steps/run-1/step-2', 'record': 'evolutions/run-1/step-2/proposer.md',
                      'tasks': [{'task': 'task-1', 'task_id': 'task_a_b', 'dir': '/runs-data/evolve-steps/run-1/step-2/task-1'}],
                      'services': [], 'attempt': 1, 'failed': None, 'cycle_steps': 3}
    FACTS_OUTER = {'user': 'proposer', 'process': 'p', 'run': 'run-1', 'cycle': '2', 'branch': 'run-1_cycle-3', 'cycle_steps': 3,
                   'commit_before': 'c0ffee', 'workdir': '/runs-data/validate-steps/run-1/cycle-2/outer/workdir', 'dsh_home': '/d',
                   'record': 'evolutions/run-1/cycle-2/outer.md', 'attempt': 1, 'failed': None,
                   'cycle_facts': 'Cycle 2 of run-1 had the step(s) `step-4`.\n\nB was kept.'}

    def build(self, config: dict, max_steps: int, web: bool = False) -> list[dict]:
        bundles = ENGINE / 'process_template/plugins/bundles'
        script = (f"import {{ build }} from '{SESSION}/lib/prompt.js'\n"
                  f"console.log(JSON.stringify(build({json.dumps({**config, 'bundles': str(bundles)})}, {max_steps}, {str(web).lower()})))")
        return json.loads(node(script))

    def test_task_prompt(self):
        sections = self.build({'role': 'task', 'facts': self.FACTS_TASK}, 300)
        # a task session's prompt is the fixed part and nothing else (r3 grills G27): no strategy follows it
        self.assertEqual([s['name'] for s in sections], ['ae-role'])
        text = sections[0]['text']
        for part in ('You are `task-5`', '`/task/TASK.md`', '`/runs-data/evolve-steps/run-1/step-2/task-5/workdir/` is yours',
                     'these, which your task allows: curl', '  - `calc_mcp` (of the plugin `calc`)', '  - `shop`',
                     'You have 300 model steps'):
            self.assertIn(part, text)
        self.assertNotIn('{{', text)
        # a task session is told nothing of what it is part of
        for word in ('process', 'evaluat', 'proposer', 'checkpoint', 'verif'):
            self.assertNotIn(word, text.lower().replace(self.FACTS_TASK['workdir'], '').replace(self.FACTS_TASK['dsh_home'], ''), word)
        bare = self.build({'role': 'task', 'facts': {**self.FACTS_TASK, 'allow': [], 'native_tools': ['files'], 'services': [],
                                                    'task_services': []}}, 0, web=True)[0]['text']
        for part in ('You have no shell', 'No plugin services run here.', 'Your task has no services of its own.', '`/finish`'):
            self.assertIn(part, bare)
        for part in ('model steps', 'reach the limit', '{{'):
            self.assertNotIn(part, bare)

    def test_proposer_prompt(self):
        sections = self.build({'role': 'proposer', 'facts': self.FACTS_PROPOSER}, 100)
        self.assertEqual([s['name'] for s in sections], ['ae-role', 'ae-plugins', 'ae-strategy/10-how-to-evolve.md', 'ae-strategy/20-how-to-build.md'])
        text = sections[0]['text']
        for part in ('You are the proposer of step `step-2` of run `run-1`', '`/runs-data/evolve-steps/run-1/step-2/proposer/workdir/` is yours',
                     'on the branch `run-1_cycle-1`', '- task-1: `task_a_b`', '<plugin>/evolutions/run-1/step-2/proposer.md',
                     'No plugin services run in this step.', 'You have 100 model steps', 'The same batch is done 3 steps running.',
                     '# The one rule', 'the checkpoint you start from (c0ffee)'):
            self.assertIn(part, text)
        self.assertNotIn('{{', text)
        self.assertNotIn('worked before you', text)
        for part in ('`{id, status, get_idx, note}`', '`human 正在找`', '`keep_current: false`', 'more than 20 MB',
                     'a hook runs `ae-check`', '`ae-as-task <command>`'):
            self.assertIn(part, text)
        for gone in ('100 MB', 'its task did not give it', 'a task withholds'):
            self.assertNotIn(gone, text)
        # a step proposer is told of its own batch's steps, and of nothing around them (r3 grills G24): no validation,
        # no outer proposer, no other cycle, no strategy to change, no frontier, no compare
        plain = (text + sections[1]['text']).replace('run-1_cycle-1', '').lower()
        for word in ('validat', 'outer', 'cycle', 'frontier', 'compar', 'evolve-proposer', 'evolve-task/', 'bundles/', 'strategy'):
            self.assertNotIn(word, plain, word)
        # what the engine requires of a plugin is shown as it is
        self.assertIn('├── index.js                optional: a dsh plugin (tools, hooks, prompt sections)', sections[1]['text'])
        self.assertIn('a task session installs every plugin. Your own session installs the system\'s plugins and none of these',
                      sections[1]['text'])
        self.assertNotIn('were also the tasks of', text)
        again = {**self.FACTS_PROPOSER, 'reward': 0.7, 'earlier': [
            {'step': 'step-3', 'dir': '/runs-data/evolve-steps/run-1/step-3', 'reward': 0.4},
            {'step': 'step-4', 'dir': '/runs-data/evolve-steps/run-1/step-4', 'reward': 0.6}]}
        text2 = self.build({'role': 'proposer', 'facts': again}, 100)[0]['text']
        for part in ('These tasks were also the tasks of step-3 and step-4, on the checkpoints those steps started from.',
                     'in `/runs-data/evolve-steps/run-1/step-3/` and `/runs-data/evolve-steps/run-1/step-4/`',
                     'the mean of its tasks\' `environment_reward` (0 to 1', '0.40 in step-3, 0.60 in step-4, 0.70 in this step'):
            self.assertIn(part, text2)
        self.assertNotIn('{{', text2)
        failed = {**self.FACTS_PROPOSER, 'attempt': 2, 'failed': {'status': 'refused', 'error': 'line one\nline two', 'committed': True}}
        text = self.build({'role': 'proposer', 'facts': failed}, 100)[0]['text']
        for part in ('# A proposer of this step worked before you', '> line one\n> line two', '`git commit --amend`'):
            self.assertIn(part, text)
        self.assertNotIn('uncommitted. Read', text)
        # the strategy is read where the engine puts it: without it, the fixed part stands alone
        script = (f"import {{ build }} from '{SESSION}/lib/prompt.js'\n"
                  f"console.log(JSON.stringify(build({json.dumps({'role': 'proposer', 'facts': self.FACTS_PROPOSER, 'bundles': '/nowhere'})}, 9, false).map((s) => s.name)))")
        self.assertEqual(json.loads(node(script)), ['ae-role', 'ae-plugins'])

    def test_outer_prompt(self):
        sections = self.build({'role': 'outer', 'facts': self.FACTS_OUTER}, 200)
        self.assertEqual([s['name'] for s in sections], ['ae-role', 'ae-templates'])
        text = sections[0]['text']
        for part in ('You are the outer proposer of cycle `2` of run `run-1`', 'one batch of tasks is done 3 steps running',
                     '`/runs-data/validate-steps/run-1/cycle-2/outer/workdir/` is yours', 'on the branch `run-1_cycle-3`',
                     'the checkpoint the next cycle starts from (c0ffee)', 'Cycle 2 of run-1 had the step(s) `step-4`.\n\nB was kept.',
                     '`bundles/evolve-proposer/evolutions/run-1/cycle-2/outer.md`', '# The one rule',
                     'Nothing of the validation goes into the strategy or into your record', 'You have 200 model steps'):
            self.assertIn(part, text)
        self.assertNotIn('{{', text)
        # what a prompt file is, is shown as it is: template syntax and all
        self.assertIn('`{{#name}}...{{/name}}`', sections[1]['text'])
        self.assertIn('`cycleSteps`', sections[1]['text'])

    def test_the_strategy_is_a_template(self):
        """ae-strategy-check: every prompt file of the strategy renders with a step's facts and nothing of the
        template syntax is left (the gate runs it on the outer proposer's commit)."""
        check = lambda d: subprocess.run(['node', str(ENGINE / 'runtime/lib/ae-strategy-check.mjs'), str(d)], capture_output=True,   # noqa: E731
                                         text=True, env={**os.environ, 'AE_SESSION_LIB': str(SESSION / 'lib/prompt.js')})
        good = ENGINE / 'process_template/plugins/bundles/evolve-proposer/prompts'
        r = check(good)
        self.assertEqual((r.returncode, r.stdout), (0, ''), r.stderr)
        d = TMP / 'strategy-check'
        w(d / '10-a.md', 'Step {{step}} of {{run}}: {{#tasks}}{{taskCount}} task(s){{/tasks}}{{^tasks}}there is none{{/tasks}}.\n')
        self.assertEqual(check(d).returncode, 0)
        w(d / '20-b.md', 'The {{validation}} says so.\n')
        r = check(d)
        self.assertEqual(r.returncode, 1)
        self.assertIn('prompts/20-b.md: {{validation}}: a value that does not exist', r.stdout)
        w(d / '20-b.md', '{{#tasks}}never closed\n')
        self.assertIn('prompts/20-b.md: {{#tasks}}', check(d).stdout)
        (d / '10-a.md').unlink()
        (d / '20-b.md').unlink()
        self.assertIn('no prompt file', check(d).stdout)

    def test_defaults_agree(self):
        """cordis.patch.yml shows the plugin's Config defaults; every role has the line its prompt opens with."""
        defaults = dshcfg.session_defaults(SESSION)
        self.assertEqual((defaults['task']['headless']['maxSteps'], defaults['proposer']['maxSteps'], defaults['outer']['maxSteps'],
                          defaults['role'], defaults['bundles']), (300, 300, 300, 'task', '/opt/ae-strategy'))
        src = (SESSION / 'index.js').read_text()
        self.assertIn("maxSteps: Schema.natural().default(300).description('model steps of a headless task session')", src)
        self.assertIn("maxSteps: Schema.natural().default(300).description('model steps of a step proposer session')", src)
        self.assertIn("maxSteps: Schema.natural().default(300).description('model steps of an outer proposer session')", src)
        self.assertIn("bundles: Schema.string().default('/opt/ae-strategy')", src)
        for role in aerules.ROLES:
            self.assertTrue((SESSION / role / 'prompt.md').is_file() and (SESSION / role / 'persona.txt').read_text().strip(), role)
        # the engine's template holds the confirmed drafts of the round (r3 grills G28, G29, G30)
        drafts = ENGINE.parent / 'formulation/r3/drafts'
        if drafts.is_dir():
            for draft, at in (('inner-fixed-prompt.md', SESSION / 'proposer/prompt.md'), ('outer-fixed-prompt.md', SESSION / 'outer/prompt.md'),
                              ('10-how-to-evolve.md', ENGINE / 'process_template/plugins/bundles/evolve-proposer/prompts/10-how-to-evolve.md')):
                self.assertEqual((drafts / draft).read_text(), at.read_text(), draft)


class ProposerTools(unittest.TestCase):
    """The proposer's structured tools (proposer/tools.js), on a clone."""
    def setUp(self):
        self.repo = tree(TMP / f'tools-{self._testMethodName}/clone')
        plugin(self.repo, 'pubmed')
        w(self.repo / '.gitignore', '/blobs/\nnode_modules/\n')
        self.base = gitx.init_repo(self.repo, 'initial')
        # the tools import dsh's packages: resolved here from dsh's own installation
        nm = self.repo.parent / 'node_modules/@deepseek-ai'
        nm.parent.mkdir(parents=True, exist_ok=True)
        if not nm.exists():
            nm.symlink_to('/usr/local/lib/node_modules/@deepseek-ai/dsh/node_modules/@deepseek-ai')
        self.tools = self.repo.parent / 'tools.js'
        shutil.copyfile(SESSION / 'proposer/tools.js', self.tools)

    def call(self, expr: str) -> dict:
        script = (f"import * as t from '{self.tools}'\n"
                  "let res\ntry { res = { ok: await (async () => (%s))() } } catch (e) { res = { error: e.message } }\n"
                  "console.log(JSON.stringify(res))") % expr
        return json.loads(node(script, cwd=self.repo.parent))

    def test_write_skill(self):
        args = {'plugin': 'pubmed', 'name': 'search-pubmed', 'description': 'Search PubMed: when a task needs the literature #1', 'body': '# How\n\nDo it.'}
        r = self.call(f"t.writeSkill({json.dumps(str(self.repo))}, {json.dumps(args)})")
        self.assertIn('Wrote pubmed/skills/search-pubmed/SKILL.md', r['ok'])
        data, why = aerules.read_skill(self.repo / 'pubmed/skills/search-pubmed/SKILL.md')
        self.assertIsNone(why)
        self.assertEqual(data['description'], args['description'])
        self.assertEqual(aerules.check_skills(self.repo / 'pubmed'), [])
        for change, why in (({'plugin': 'nothere'}, 'there is no plugin'), ({'name': 'Bad Name'}, 'lowercase kebab-case'),
                            ({'description': ' '}, 'description is empty'), ({'body': ''}, 'body is empty'), ({'plugin': '../x'}, "a plugin's name")):
            self.assertIn(why, self.call(f"t.writeSkill({json.dumps(str(self.repo))}, {json.dumps({**args, **change})})")['error'])

    def test_write_evolution_record(self):
        facts = {'commit_before': self.base, 'record': 'evolutions/run-1/step-2/proposer.md'}
        w(self.repo / 'pubmed/index.js', 'export const name = "pubmed"\n')
        w(self.repo / 'dataset-icd/README.md', 'new\n')
        args = {'global_summary': 'Two changes: a tool and a rule.', 'modifications': [
            {'plugin': 'pubmed', 'modification': 'index.js: a tool', 'reasons_and_evidences': 'run-1/step-2 task-1: it searched by hand'},
            {'plugin': 'dataset-icd', 'modification': 'a data set', 'reasons_and_evidences': 'every task'},
            {'plugin': 'pubmed', 'modification': 'second thing', 'reasons_and_evidences': 'r'}]}
        call = lambda a, session='"session-9"': self.call(  # noqa: E731
            f"t.writeRecords({json.dumps(str(self.repo))}, {json.dumps(facts)}, {session}, {json.dumps(a)})")
        r = call(args)
        self.assertIn('Wrote 2 record(s)', r.get('ok', r.get('error')))
        text = (self.repo / 'pubmed/evolutions/run-1/step-2/proposer.md').read_text()
        data, why = aerules.read_record(text)
        self.assertIsNone(why)
        self.assertEqual((data['modified plugins'], data['commit_before'], data['proposer session id']),
                         (['dataset-icd', 'pubmed'], self.base, 'session-9'))
        self.assertIn('## modification 2', text)
        self.assertNotIn('## modification 2', (self.repo / 'dataset-icd/evolutions/run-1/step-2/proposer.md').read_text())
        tip = gitx.commit_all(self.repo, 'the step')
        p = type('P', (), {'plugins': self.repo})()
        self.assertEqual(gate.record_problems(p, self.base, tip, 'run-1/step-2'), [])     # what the tool writes passes the gate
        self.assertIn('no modification names', call({**args, 'modifications': args['modifications'][:1]})['error'])
        self.assertIn('does not change', call({**args, 'modifications': args['modifications'] + [
            {'plugin': 'calc', 'modification': 'm', 'reasons_and_evidences': 'r'}]})['error'])
        self.assertIn('global_summary is empty', call({**args, 'global_summary': ''})['error'])
        self.assertIn('session id is not known', call(args, session='undefined')['error'])

    def test_the_outer_proposers_record(self):
        """The same tool writes the outer proposer's record of a change to the strategy, where its gate looks for it."""
        s = aerules.PROPOSER_BUNDLE
        facts = {'commit_before': self.base, 'record': 'evolutions/run-1/cycle-2/outer.md'}
        w(self.repo / s / 'prompts/10-how.md', '# How to work\n\nAct on a cause that many sessions share.\n')
        args = {'global_summary': 'One rule.', 'modifications': [
            {'plugin': s, 'modification': '10-how.md: a rule on causes', 'reasons_and_evidences': 'step-4, step-5: changes made for one task'}]}
        r = self.call(f"t.writeRecords({json.dumps(str(self.repo))}, {json.dumps(facts)}, \"session-3\", {json.dumps(args)})")
        self.assertIn(f'Wrote 1 record(s): {s}/evolutions/run-1/cycle-2/outer.md', r.get('ok', r.get('error')))
        tip = gitx.commit_all(self.repo, 'the outer proposer')
        changed = gitx.changed_files(self.repo, self.base, tip)
        added = {path: gitx.show(self.repo, tip, path) for st, path in changed if st == 'A' and aerules.RECORD.match(path)}
        self.assertEqual(aerules.check_outer_change([path for _st, path in changed], added, 'run-1/cycle-2', self.base), [])
        self.assertEqual(self.call('t.STRATEGY'), {'ok': s})

    def test_request_raw_resource(self):
        d = self.repo.parent / 'requests'
        d.mkdir()
        answer = ("import { readdirSync, writeFileSync, readFileSync } from 'node:fs'\n"
                  f"const d = {json.dumps(str(d))}\n"
                  "const timer = setInterval(() => { for (const f of readdirSync(d)) if (f.endsWith('.request.json')) {\n"
                  "  const req = JSON.parse(readFileSync(d + '/' + f, 'utf8'))\n"
                  "  writeFileSync(d + '/' + f.replace('.request.json', '.result.json'), JSON.stringify(req.request.id === 'bad' ? { ok: false, error: 'no' } : { ok: true, id: req.request.id, get: 1, dir: 'raw_resources/' + req.request.id + '/get_1' }))\n"
                  "  clearInterval(timer) } }, 50)\n")
        args = {'id': 'drugbank', 'title': 't', 'source': 's', 'where': 'w', 'what_to_do': 'd', 'what_goes_in_files': 'f', 'purpose': 'p', 'scripts': ['a.sh']}
        script = (f"import * as t from '{self.tools}'\n{answer}"
                  f"let res\ntry {{ res = {{ ok: await t.requestRawResource(d, {json.dumps(args)}, 5000) }} }} catch (e) {{ res = {{ error: e.message }} }}\n"
                  "console.log(JSON.stringify(res))")
        r = json.loads(node(script, cwd=self.repo.parent))
        self.assertIn('raw_resources/drugbank/get_1/request_human.md is written', r['ok'])
        req = json.loads(next(d.glob('*.request.json')).read_text())
        self.assertEqual((req['kind'], req['request']['scripts']), ('raw_resource', ['a.sh']))
        for f in d.iterdir():
            f.unlink()
        r = json.loads(node(script.replace('"drugbank"', '"bad"'), cwd=self.repo.parent))
        self.assertIn('the request was not made: no', r['error'])


class BoxTools(unittest.TestCase):
    """ae-check and ae-blob on a clone (as in a proposer's box, where they find the clone by $AE_WORKDIR). A step
    proposer's clone is one of its view: it has no bundles/."""
    def setUp(self):
        self.repo = tree(TMP / f'box-{self._testMethodName}/clone')
        shutil.rmtree(self.repo / 'bundles')
        plugin(self.repo, 'pubmed', skill='search')
        w(self.repo / '.gitignore', '/blobs/\n')
        self.base = gitx.init_repo(self.repo, 'initial')
        self.env = {**os.environ, 'AE_WORKDIR': str(self.repo), 'AE_BASE': self.base, 'AE_RUN_STEP': 'run-1/step-1',
                    'GIT_CONFIG_COUNT': '1', 'GIT_CONFIG_KEY_0': 'safe.directory', 'GIT_CONFIG_VALUE_0': '*'}

    def tool(self, *cmd: str) -> subprocess.CompletedProcess:
        return subprocess.run([str(ENGINE / 'runtime/bin' / cmd[0]), *cmd[1:]], env=self.env, capture_output=True, text=True, cwd=self.repo)

    def test_check(self):
        r = self.tool('ae-check')
        self.assertEqual((r.returncode, r.stdout), (0, ''))
        w(self.repo / 'pubmed/index.js', 'export const name = "pubmed"\n')
        w(self.repo / 'pubmed/skills/bad/SKILL.md', 'no header\n')
        w(self.repo / 'notes.txt', 'outside\n')
        r = self.tool('ae-check')
        self.assertEqual(r.returncode, 1)
        for part in ('pubmed: skills/bad/SKILL.md: no session would load this skill', 'pubmed: changed without its evolution record',
                     'notes.txt: a file outside every plugin'):
            self.assertIn(part, r.stdout)
        self.assertIn('ae-check: 1 plugin(s), 3 problem(s)', r.stderr)
        (self.repo / 'notes.txt').unlink()
        shutil.rmtree(self.repo / 'pubmed/skills/bad')
        w(self.repo / 'pubmed/evolutions/run-1/step-1/proposer.md', record(['pubmed'], self.base))
        self.assertEqual(self.tool('ae-check').returncode, 0)
        gitx.commit_all(self.repo, 'one')
        w(self.repo / 'pubmed/README.md', 'x')
        gitx.commit_all(self.repo, 'two')
        self.assertIn('2 commits on top of', self.tool('ae-check').stdout)
        self.assertEqual(self.tool('ae-check', 'pubmed').returncode, 1)
        self.assertIn('no plugin nothere', self.tool('ae-check', 'nothere').stderr)

    def test_check_counts_what_the_change_brings_in(self):
        w(self.repo / 'pubmed/skills/old/SKILL.md', 'no header\n')                 # a problem the checkpoint has
        w(self.repo / 'pubmed/evolutions/run-0/step-1/proposer.md', record(['pubmed'], 'x'))
        self.base = gitx.commit_all(self.repo, 'a checkpoint with a problem')
        self.env['AE_BASE'] = self.base
        r = self.tool('ae-check')
        self.assertEqual((r.returncode, r.stdout), (0, ''))
        self.assertIn('1 problem(s) the checkpoint you started from already had', r.stderr)
        self.assertIn('pubmed: skills/old/SKILL.md: no session would load this skill', r.stderr)
        w(self.repo / 'pubmed/skills/new/SKILL.md', 'no header either\n')
        w(self.repo / 'pubmed/evolutions/run-1/step-1/proposer.md', record(['pubmed'], self.base))
        r = self.tool('ae-check')
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout.strip().split('\n'), ['pubmed: skills/new/SKILL.md: no session would load this skill: ' + r.stdout.split(': ', 3)[-1].strip()])

    def test_bundles_are_not_a_step_proposers(self):
        w(self.repo / 'bundles/evolve-proposer/prompts/how.md', '# My own strategy\n')
        w(self.repo / 'pubmed/README.md', 'x\n')
        w(self.repo / 'pubmed/evolutions/run-1/step-1/proposer.md', record(['bundle-evolve-proposer', 'pubmed'], self.base))
        w(self.repo / 'bundles/evolve-proposer/evolutions/run-1/step-1/proposer.md', record(['bundle-evolve-proposer', 'pubmed'], self.base))
        r = self.tool('ae-check')
        self.assertEqual(r.returncode, 1)
        self.assertIn('bundles/evolve-proposer/prompts/how.md: `bundles/` is not yours to change', r.stdout)
        shutil.rmtree(self.repo / 'bundles')
        w(self.repo / 'pubmed/evolutions/run-1/step-1/proposer.md', record(['pubmed'], self.base))
        self.assertEqual(self.tool('ae-check').returncode, 0)

    def test_check_as_the_outer_proposer(self):
        """The outer proposer's clone is one of the repository itself: ae-check holds it to the strategy's prompt files
        and its record (AE_ROLE, or .git/ae-role)."""
        s = aerules.PROPOSER_BUNDLE
        w(self.repo / s / 'prompts/10-how.md', '# How to work\n\nStep {{step}}.\n')
        self.base = gitx.commit_all(self.repo, 'a checkpoint with a strategy')
        self.env.update({'AE_ROLE': 'outer', 'AE_BASE': self.base, 'AE_RUN_STEP': 'run-1/cycle-2'})
        r = self.tool('ae-check')
        self.assertEqual((r.returncode, r.stdout), (1, 'your commit changes no prompt file of the strategy: a record without a change is no '
                                                    'commit (to leave the strategy as it is, do not commit)\n'))
        w(self.repo / s / 'prompts/10-how.md', '# How to work\n\nStep {{step}}.\n\nAct on a cause that many sessions share.\n')
        r = self.tool('ae-check')
        self.assertIn(f'{s}: changed without its evolution record {s}/evolutions/run-1/cycle-2/outer.md', r.stdout)
        rec = record(['bundle-evolve-proposer'], self.base)
        w(self.repo / s / 'evolutions/run-1/cycle-2/outer.md', rec)
        self.assertIn('modification 1 names no evolve step', self.tool('ae-check').stdout)
        w(self.repo / s / 'evolutions/run-1/cycle-2/outer.md', rec.replace('evidences: r', 'evidences: step-4 and step-5 show it'))
        r = self.tool('ae-check')
        self.assertEqual((r.returncode, r.stdout), (0, ''), r.stderr)
        self.assertIn('ae-check: the strategy, ok (its templates not rendered: --compose)', r.stderr)
        w(self.repo / 'pubmed/README.md', 'a plugin is not the outer proposer\'s\n')
        self.assertIn('pubmed/README.md: not yours to change', self.tool('ae-check').stdout)
        (self.repo / 'pubmed/README.md').unlink()
        self.env.pop('AE_ROLE')
        w(self.repo / '.git/ae-role', 'outer\n')
        w(self.repo / '.git/ae-base', self.base + '\n')
        self.assertEqual(self.tool('ae-check').returncode, 0)
        gitx.commit_all(self.repo, 'one')
        (self.repo / s / 'prompts/10-how.md').unlink()
        r = self.tool('ae-check')
        self.assertIn('no prompt file', r.stdout)

    def test_blob(self):
        f = w(self.repo / 'pubmed/assets/table.csv', 'a,b\n')
        d = w(self.repo / 'pubmed/assets/set/one.txt', '1').parent
        r = self.tool('ae-blob', 'add', str(f), 'pubmed/assets/set')
        self.assertEqual(r.returncode, 0, r.stderr)
        name = aerules.blob_of(f)
        self.assertTrue(name and name.endswith('.csv') and (self.repo / 'blobs' / name).is_file())
        self.assertEqual(f.read_text(), 'a,b\n')
        self.assertTrue(aerules.blob_of(d).endswith('.d') and (d / 'one.txt').read_text() == '1')
        self.assertIn('already a blob link', self.tool('ae-blob', 'add', str(f)).stdout)
        checked = self.tool('ae-check', 'pubmed').stdout          # the links are fine; the change still needs its record
        self.assertEqual([line for line in checked.splitlines() if 'evolution record' not in line], [])
        self.assertIn(f'{name}\tok', self.tool('ae-blob', 'ls').stdout)
        self.assertNotEqual(self.tool('ae-blob', 'add', str(self.repo / '.gitignore')).returncode, 0)


if __name__ == '__main__':
    try:
        unittest.main(verbosity=1)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
