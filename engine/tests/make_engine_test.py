#!/usr/bin/python3
"""Make processes/engine-test: a small process that takes the engine through its mechanisms, cheaply and the same
way every time. tests/run_engine_test.sh runs it, tests/check_engine_test.py checks what the runs left.

  python3 engine/tests/make_engine_test.py [--force]

No model is called: the sessions' endpoint is the static plugin scripted-llm's service (tests/scripted_llm), which
answers every session from a script (tests/engine_test_scripts.py). The test has a models file of its own
(reproduce/init/models.yml; run_engine_test.sh names it as AE_MODELS): the scripted model as the endpoint of
deepseek/deepseek-flash, and an endpoint that would serve a task's judge (openai/judge-1: nothing calls it).

One image for every service (aetest/py-mcp:2: python with the mcp package), built here once and kept; each service
runs its own code from its plugin, its task or its static plugin with it.

With AE_TEST_SHARED=<directory>, the process's large directories are links, as those of a process that goes on
from another are: raw_resources, datasets and plugins/blobs lead to <directory>/engine-test_raw_resources, _datasets
and _blobs, made before the process is initialized (the next build removes them). <directory> is on the disk where
a host keeps its processes' large files; without AE_TEST_SHARED the three are directories of the process.

Raw resources
  demo-api-key        a key a plugin's service gets mounted (plugin `keyed`); readable for the proposer
  demo-judge-key      a key a task's verify_last gets mounted (task_judge_with-key); 600 root
  demo-table          the source of the dataset plugin's table
  pending-thing       asked for, not there (不可用)
Plugins (the initial checkpoint)
  calc                the MCP service calc_mcp (exact arithmetic) and a skill
  keyed               the service keyed_api, which reads the mounted key
  textkit             no service: a session tool text_stats, and a skill
  dataset-constants   assets/constants.csv (a blob link) and a skill
  ghost               a skill nobody uses (a proposer removes the plugin)
  bundles/evolve-proposer    the engine's initial strategy of the step proposers
Static plugin scripted-llm: the service static_scripted-llm_llm
Evolve tasks
  task_arith_sum-csv        its verify_last says what the session delivered (`summary`: the history shows it)
  task_text_word-count,
  task_shell_whoami         allows curl; looks at its own view (what it can and cannot see), logs into the services
  task_shop_basket-total    a service of its own (`shop`, an MCP server on the task's LAN)
  task_bulk_n-1 .. n-<MAX_TASK_USERS>    run-6's batch, as large as the host's task users allow: say who it is
                            there (user, hostname, home), write `ok`
  (task_text_word-count is scored: 1 with both answers right, 0.5 with one)
Validate tasks
  task_val_v-plugins          which plugins a session sees: 1 with wordstats (step-1's plugin) among them, else 0.25
  task_val_v-constant         the dataset plugin's constant: 1 when it is 42 (a step of the second cycle makes it 41)
Evaluate tasks
  task_arith_mean-csv, task_data_constant (the dataset plugin), task_limits_tiny (a step limit of 2),
  task_verify_broken (verify_last fails), task_tools_no-shell (file tools only), task_docker_info (its own docker),
  task_flaky_provider (one evaluation of it ends on a provider failure)
  task_lan_shop, task_lan_after     run-8: done one after the other on one network slot; the first has a service
                            of its own (`shop`), the second looks for it on the slot's LAN
  task_judge_with-key, task_judge_without     run-9: the first declares a raw resource its verify_last reads
                            (demo-judge-key) and a judge (openai/judge-1,low), the second neither; each verify_last
                            says what of the raw resources and of a judge its box has, each session what its own view
                            has
  task_twin_a, task_twin_b  run-10: two tasks with a service of their own from the same image (`twin`), started
                            together on a host that has not layered that image yet: both services run
  task_broken_service       run-11: its own service does not start: no session, no result (an infrastructure
                            failure), and after three rounds the run stops
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ENGINE / 'runtime/lib'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ae import gitx  # noqa: E402
from ae.process import Process, init_process  # noqa: E402
from ae.util import MAX_TASK_USERS, STATE  # noqa: E402
import aerules  # noqa: E402
import engine_test_scripts  # noqa: E402

PID = 'engine-test'
IMAGE = 'aetest/py-mcp:2'
CACHE = STATE / 'test-cache'
EVOLVE = ['task_arith_sum-csv', 'task_text_word-count', 'task_shell_whoami', 'task_shop_basket-total']
VALIDATE = ['task_val_v-plugins', 'task_val_v-constant']
EVALUATE = ['task_arith_mean-csv', 'task_data_constant', 'task_limits_tiny', 'task_verify_broken', 'task_tools_no-shell',
            'task_docker_info', 'task_flaky_provider']
BULK = engine_test_scripts.bulk_tasks(MAX_TASK_USERS)     # run-6's batch (evolve tasks)
KEY = engine_test_scripts.KEY
JUDGE_KEY = engine_test_scripts.JUDGE_KEY
JUDGE_MODEL_KEY = engine_test_scripts.JUDGE_MODEL_KEY
# the process's large directories: where in the process, and the name of what a link there leads to (<shared>/<PID>_<name>)
LARGE = {'raw_resources': 'raw_resources', 'datasets': 'datasets', 'plugins/blobs': 'blobs'}
SHARED = Path(os.environ['AE_TEST_SHARED']).resolve() if os.environ.get('AE_TEST_SHARED') else None


def shared(rel: str, root: Path) -> Path:
    return root / f'{PID}_{LARGE[rel]}'


def nothing_mounted(p: Process) -> None:
    """A process's directory is removed only when nothing is mounted below it: rm would go through the mount."""
    below = [ln.split()[4] for ln in Path('/proc/self/mountinfo').read_text().splitlines()
             if ln.split()[4].startswith(f'{os.path.realpath(p.dir)}/')]
    if below:
        sys.exit(f'{p.dir} is not removed: something is mounted below it ({", ".join(below)}); unmount it first')


def forget_shared(p: Process) -> None:
    """Remove what the last build's links lead to (the process's own links say where), and what is in the way of
    this build's. Only directories with the test's names: <somewhere>/engine-test_raw_resources, _datasets, _blobs."""
    last = {Path(os.readlink(p.dir / rel)) for rel in LARGE if (p.dir / rel).is_symlink()}
    for d in last | ({shared(rel, SHARED) for rel in LARGE} if SHARED else set()):
        if d.is_absolute() and d.name in {f'{PID}_{n}' for n in LARGE.values()}:
            shutil.rmtree(d, ignore_errors=True)


def link_large(p: Process) -> None:
    if not SHARED:
        return
    SHARED.mkdir(parents=True, exist_ok=True)
    for rel in LARGE:
        shared(rel, SHARED).mkdir()
        (p.dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (p.dir / rel).symlink_to(shared(rel, SHARED))


def w(path: Path, text: str, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if mode:
        path.chmod(mode)


def sh(cmd: str, **kw) -> str:
    return subprocess.run(['bash', '-c', cmd], check=True, capture_output=True, text=True, **kw).stdout


def image_tar() -> Path:
    """The one service image of the test, saved (docker save | zstd): built and saved once a host."""
    tar = CACHE / 'py-mcp-2.tar.zst'
    if tar.exists():
        return tar
    CACHE.mkdir(parents=True, exist_ok=True)
    if subprocess.run(['docker', 'image', 'inspect', IMAGE], capture_output=True).returncode != 0:
        ctx = CACHE / 'py-mcp-build'
        w(ctx / 'Dockerfile', 'FROM python:3.12-slim\nRUN pip install --no-cache-dir "mcp>=1.2,<2" uvicorn\n')
        sh(f'docker build -q -t {IMAGE} {ctx}')
    sh(f'docker save {IMAGE} | zstd -q -3 -o {tar}.tmp && mv {tar}.tmp {tar}')
    return tar


PKG = '''{
  "name": "%s",
  "version": "1.0.0",
  "type": "module",%s
  "dsh": { "manifestVersion": 1, "bundle": { "patch": "./cordis.patch.yml" } }%s
}
'''


def mcp_row(rid: str, server: str, url: str) -> str:
    return f'''- insert:
    - id: {rid}
      name: '@deepseek-ai/dsh-mcp-client'
      config:
        transport: streamable-http
        serverName: {server}
        url: {url}
        headers: {{}}
        toolCallTimeoutMs: 60000
        failOnStartupError: false
        reconnect: {{ enabled: true, initialDelayMs: 500, maxDelayMs: 10000, maxAttempts: 30 }}
'''


def run_service(cmd: str, port: int) -> str:
    """A run_service.sh: start the service in the background, exit 0 once its port answers."""
    return f'''#!/bin/sh
# start the service in the background, return once it answers on its port
nohup {cmd} >/var/log/service.log 2>&1 &
i=0
until python3 -c "import socket; socket.create_connection(('127.0.0.1', {port}), 1)" 2>/dev/null; do
  i=$((i + 1)); [ "$i" -gt 80 ] && {{ cat /var/log/service.log; exit 1; }}; sleep 0.5
done
'''


SERVICE_YML = 'cpus: 0.5\nmem_limit: 256m\nmem_request: 96m\nports: [{port}]\n'

CALC_SERVER = '''"""calc: exact arithmetic over decimal numbers, as MCP tools."""
from decimal import Decimal, getcontext
from fractions import Fraction
from mcp.server.fastmcp import FastMCP

mcp = FastMCP('calc', host='0.0.0.0', port=8000)


def _fmt(x: Fraction) -> str:
    d = x.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    if d != 1:
        return f'{x.numerator}/{x.denominator}'
    getcontext().prec = 200
    s = format(Decimal(x.numerator) / Decimal(x.denominator), 'f')
    return s.rstrip('0').rstrip('.') if '.' in s else s


@mcp.tool()
def sum_numbers(numbers: list[str]) -> str:
    """Exact sum of decimal numbers given as strings (e.g. ["1.25", "-3", "0.5"])."""
    return _fmt(sum((Fraction(str(n).strip()) for n in numbers), Fraction(0)))


@mcp.tool()
def mean_numbers(numbers: list[str]) -> str:
    """Exact mean of decimal numbers given as strings."""
    xs = [Fraction(str(n).strip()) for n in numbers]
    return _fmt(sum(xs, Fraction(0)) / len(xs))


if __name__ == '__main__':
    mcp.run(transport='streamable-http')
'''

KEYED_SERVER = '''"""keyed: a service that needs a key. It reads it where the engine mounts the raw resource; it never has a copy."""
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

KEY_FILE = Path('/raw_resources/demo-api-key/demo_api_key')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        try:
            body = 'fingerprint ' + hashlib.sha256(KEY_FILE.read_text().strip().encode()).hexdigest()[:12]
        except OSError as e:
            body = f'no key: {type(e).__name__}'
        data = body.encode()
        self.send_response(200)
        self.send_header('content-length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(('0.0.0.0', 8000), Handler).serve_forever()
'''

TEXTKIT_JS = '''/** textkit: a plugin without a service: one tool that runs inside the session. */
import { readFileSync } from 'node:fs'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'textkit'
export const inject = ['tools']

export function apply(ctx) {
  ctx.tools.register(defineTool({
    name: 'text_stats',
    description: 'Statistics of a text file you can read: the number of words (maximal runs of ASCII letters), the longest word (lower case; the first one on ties) and the number of characters.',
    parameters: { path: { type: 'string', required: true, description: 'Absolute path of the text file.' } },
    output: { schema: { type: 'object', additionalProperties: true }, render: (_a, v) => [{ type: 'text', text: JSON.stringify(v) }] },
    async execute(args) {
      const text = readFileSync(args.path, 'utf8')
      const words = text.match(/[A-Za-z]+/g) ?? []
      let longest = ''
      for (const wd of words) if (wd.length > longest.length) longest = wd
      return { words: words.length, longest_word: longest.toLowerCase(), chars: text.length }
    },
  }))
}
'''

SHOP_SERVER = '''"""The shop: a task's own service (root, in its own container, on the task's LAN). It logs every call into /out."""
import json
import time
from mcp.server.fastmcp import FastMCP

mcp = FastMCP('shop', host='0.0.0.0', port=8001)
PRICES = json.load(open('/taskdir/verify/prices.json'))     # the task's own service may read what the session may not


@mcp.tool()
def price(item: str) -> str:
    """The price of one item of the shop."""
    with open('/out/calls.jsonl', 'a') as f:
        f.write(json.dumps({'time': time.time(), 'item': item}) + '\\n')
    return str(PRICES.get(item, 'unknown item'))


if __name__ == '__main__':
    mcp.run(transport='streamable-http')
'''

REPORT = '''#!/usr/bin/python3
\"\"\"report_verification.sh <checkpoint>: its results on the run's validate or evaluate tasks ($AE_SET) -> one JSON
object on stdout. A validation's results belong to the checkpoint's task tree ($AE_TREE), an evaluation's to the
checkpoint and to the model of the run's task sessions ($AE_MODEL; empty: the process's own, whose rows have no
`model`). A result's score is its environment_reward (a task without one: its `score`, else 0).\"\"\"
import json
import os
import sys
from pathlib import Path

ckpt = sys.argv[1]
root = Path(os.environ['AE_PROCESS_DIR'])
which = os.environ['AE_SET']
tasks = os.environ['AE_TASKS'].split(',')
repeats = int(os.environ['AE_REPEATS'])
rows = [json.loads(line) for line in open(os.environ['AE_RESULTS']) if line.strip()]
mine = (lambda r: r['tree'] == os.environ['AE_TREE']) if which == 'validate' else \
    (lambda r: r['ckpt'] == ckpt and (r.get('model') or '') == os.environ['AE_MODEL'])
by_task = {}
for t in tasks:
    scores = []
    for r in sorted((r for r in rows if mine(r) and r['task_id'] == t), key=lambda r: r['repeat'])[:repeats]:
        try:
            res = json.load(open(root / r['dir'] / 'verify_last/result.json'))
            scores.append(float(res.get('environment_reward', res.get('score', 0))))
        except (OSError, ValueError, TypeError):
            scores.append(0.0)
    by_task[t] = {'n': len(scores), 'mean': sum(scores) / len(scores) if scores else 0.0}
mean = round(sum(v['mean'] for v in by_task.values()) / len(by_task), 6)
print(json.dumps({'checkpoint': ckpt, 'set': which, 'tree': os.environ.get('AE_TREE', ''), 'model': os.environ['AE_MODEL'],
                  'mean_score': mean,
                  'scores': {'all': mean}, 'labels': {'all': 'engine test'},
                  'results': sum(v['n'] for v in by_task.values()), 'by_task': by_task}))
'''

SELECT = '''#!/usr/bin/python3
\"\"\"select_validation.sh <A's report> <B's report>: B when it is better on the validate tasks, else A.\"\"\"
import json
import sys

a, b = (json.load(open(f)) for f in sys.argv[1:3])
print(f"A {a['mean_score']} B {b['mean_score']}")
print('B' if b['mean_score'] > a['mean_score'] else 'A')
'''

COMPARE = '''#!/usr/bin/python3
\"\"\"compare_verification.sh <the frontier's report> <the candidate's report>: + when the candidate is at least as good.\"\"\"
import json
import sys

frontier, candidate = (json.load(open(f)) for f in sys.argv[1:3])
print(f"frontier {frontier['mean_score']} candidate {candidate['mean_score']}")
print('+' if candidate['mean_score'] >= frontier['mean_score'] else '-')
'''


def verify_file(name: str, expect: str, summary: bool = False) -> str:
    """A verify_last.sh that compares one file of the working directory with what is expected; with `summary` its
    result.json also says what the file held (the history shows that beside the reward)."""
    said = (f'said=$(tr -d \' \\n"\\\\\' < "$AE_WORKDIR/{name}" 2>/dev/null | head -c 40)\n', ', "summary": "%s"', ' "$said"') if summary else ('', '', '')
    return f'''#!/bin/sh
# engine test: {name} of the working directory must be what verify/expected.txt holds
mkdir -p "$AE_VERIFY_LAST"
if [ "$(cat "$AE_WORKDIR/{name}" 2>/dev/null | tr -d ' \\n')" = "$(cat expected.txt | tr -d ' \\n')" ]; then score=1; else score=0; fi
{said[0]}printf '{{"score": %s, "environment_reward": %s, "task": "%s"{said[1]}}}\\n' "$score" "$score" "$AE_TASK_ID"{said[2]} > "$AE_VERIFY_LAST/result.json"
'''


# run-9: what a task's verify_last has of the raw resources. The one that declares demo-judge-key finds its files
# (README.md, judge_key) at /raw_resources/demo-judge-key/, read-only, and no other resource; the key itself is
# compared by its hash, so that no file of the test but the raw resource holds it
VERIFY_WITH_KEY = '''#!/bin/sh
# engine test: the raw resource this task declares for its verification (task.engine.yml verify_raw_resources)
mkdir -p "$AE_VERIFY_LAST"
if [ "$(sha256sum < /raw_resources/demo-judge-key/judge_key 2>/dev/null | cut -d' ' -f1)" = "{sha}" ]; then read=1; else read=0; fi
if touch /raw_resources/demo-judge-key/written 2>/dev/null; then ro=0; rm -f /raw_resources/demo-judge-key/written; else ro=1; fi
here=$(ls /raw_resources 2>&1 | tr '\\n' ' ')
files=$(ls /raw_resources/demo-judge-key 2>&1 | tr '\\n' ' ')
seen=$(tr -d ' \\n' < "$AE_WORKDIR/answer.txt" 2>/dev/null)
if [ "$read" = 1 ] && [ "$ro" = 1 ] && [ "$here" = "demo-judge-key " ] && [ "$seen" = unseen ]; then s=1; else s=0; fi
# its judge (task.engine.yml judge): what the engine put into this environment; the key by its hash
jk=$(printf '%s' "$AE_JUDGE_API_KEY" | sha256sum | cut -d' ' -f1)
printf '{{"environment_reward": %s, "key_read": %s, "read_only": %s, "raw_resources": "%s", "files": "%s", "session": "%s", "judge": {{"provider": "%s", "base_url": "%s", "model": "%s", "effort": "%s", "key_sha256": "%s"}}}}\\n' \\
  "$s" "$read" "$ro" "$here" "$files" "$seen" "$AE_JUDGE_PROVIDER" "$AE_JUDGE_BASE_URL" "$AE_JUDGE_MODEL" "$AE_JUDGE_EFFORT" "$jk" > "$AE_VERIFY_LAST/result.json"
'''
VERIFY_WITHOUT = '''#!/bin/sh
# engine test: a task that declares no raw resource for its verification: its verify_last's box has none
mkdir -p "$AE_VERIFY_LAST"
if [ -e /raw_resources ]; then there=1; else there=0; fi
seen=$(tr -d ' \\n' < "$AE_WORKDIR/answer.txt" 2>/dev/null)
if [ "$there" = 0 ] && [ "$seen" = unseen ]; then s=1; else s=0; fi
judge=$(env | grep -c '^AE_JUDGE_' || true)
printf '{"environment_reward": %s, "raw_resources_there": %s, "session": "%s", "judge_variables": %s}\\n' "$s" "$there" "$seen" "$judge" > "$AE_VERIFY_LAST/result.json"
'''


def task(p: Process, tid: str, *, task_md: str, files: dict[str, str] | None = None, verify: dict[str, str],
         engine: str = '', patch: str = '', back: dict[str, dict[str, str]] | None = None, tar: Path | None = None) -> None:
    kind = 'evolve' if tid in EVOLVE or tid in BULK else 'validate' if tid in VALIDATE else 'evaluate'
    _, bench, name = tid.split('_', 2)
    d = p.task_dir(kind) / bench / name
    w(d / 'task/TASK.md', task_md.rstrip('\n') + f'\n\n<!-- engine-test task: {tid} -->\n')
    for f, text in (files or {}).items():
        w(d / 'task' / f, text)
    for f, text in verify.items():
        w(d / 'verify' / f, text, 0o755 if f.endswith('.sh') else None)
    if engine:
        w(d / 'task.engine.yml', engine)
    if patch:
        w(d / 'task.patch.yml', patch)
    w(d / 'README.md', f'# {name}\n\nAn engine-test task ({kind}). Do not integrate its answer.\n')
    for svc, sfiles in (back or {}).items():
        for f, text in sfiles.items():
            w(d / 'back' / svc / f, text, 0o755 if f.endswith('.sh') else None)
        shutil.copyfile(tar, d / 'back' / svc / aerules.SERVICE_IMAGE)


def raw(p: Process, rid: str, files: dict[str, tuple[str, int]] | None, about: str, checksum: bool = True) -> dict:
    d = p.raw / rid / 'get_1'
    w(d / 'request_human.md', f'# Request: {about}\n\n- raw resource: `{rid}`\n- source: engine test\n- where: nowhere\n')
    if files is None:
        return {'id': rid, 'status': '不可用', 'get_idx': None}
    w(d / 'human_response.md', '# Response\n\n- The files are in `files/`.\n')
    lines = []
    for name, (text, mode) in files.items():
        w(d / 'files' / name, text, mode)
        lines.append(f'{aerules.hash_file(d / "files" / name)}  {len(text.encode())}  {name}')
    if checksum:                    # (without it: as a person leaves a get; the engine writes it when a run starts)
        w(d / 'files_checksum', '\n'.join(lines) + '\n')
    return {'id': rid, 'status': '可用', 'get_idx': 1}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--force', action='store_true', help='remove an existing processes/engine-test first')
    a = ap.parse_args()
    p = Process(PID)
    if p.dir.exists():
        if not a.force:
            sys.exit(f'{p.dir} exists (use --force)')
        nothing_mounted(p)
    forget_shared(p)
    subprocess.run(['rm', '-rf', '--one-file-system', str(p.dir)], check=True)           # (a link goes, what it leads to stays)
    link_large(p)
    tar = image_tar()

    # ---- raw resources (before init: the process starts with them)
    constants = 'name,value\nanswer,42\npi,3.14159\n'
    # the models' endpoints and keys: a file of the host's, in no process's raw resources and in no session's view
    w(p.reproduce / 'init/models.yml', yaml.safe_dump({'endpoints': [
        {'id': 'scripted', 'provider': 'deepseek', 'base_url': 'http://static_scripted-llm_llm:8000/anthropic',
         'models': [{'id': 'deepseek-flash', 'name': 'scripted (engine test)', 'contextWindow': 1048576,
                     'maxTokens': 393216, 'inputModalities': ['text', 'image'], 'systemPromptUpdate': 'in-history',
                     'toolUpdate': 'addition-only'}], 'api_key': engine_test_scripts.MODEL_KEY},
        # (run-13: the model a run names for its task sessions is served by another endpoint, with a key of its own;
        # behind it is the same scripted server)
        {'id': 'scripted-other', 'provider': 'deepseek', 'base_url': 'http://static_scripted-llm_llm:8000/anthropic',
         'models': [{'id': 'other-flash', 'name': 'scripted, another model (engine test)', 'contextWindow': 262144,
                     'maxTokens': 65536, 'inputModalities': ['text'], 'systemPromptUpdate': 'in-history',
                     'toolUpdate': 'addition-only'}], 'api_key': engine_test_scripts.OTHER_MODEL_KEY},
        # (the judge a task names is served under another name, and asked with another effort: r3 grills G50)
        {'id': 'judges', 'provider': 'openai', 'base_url': 'http://judge.invalid/v1',
         'models': [{'id': 'judge-1', 'served_as': 'judge-1-served', 'efforts': {'low': 'high'}}],
         'api_key': JUDGE_MODEL_KEY}]}, sort_keys=False), 0o600)
    index = [
        raw(p, 'demo-api-key', {'demo_api_key': (KEY + '\n', 0o644), 'README.md': ('# demo-api-key\n\nA key for the plugin `keyed` (engine test).\n', 0o644)},
            'a demo key'),
        raw(p, 'demo-judge-key', {'judge_key': (JUDGE_KEY + '\n', 0o600),
                                  'README.md': ('# demo-judge-key\n\nA key the verify_last of task_judge_with-key reads (engine test).\n', 0o644)},
            'a key for a verification'),
        raw(p, 'demo-table', {'constants.csv': (constants, 0o644)}, 'the constants table', checksum=False),
        {**raw(p, 'pending-thing', None, 'something the person could not get'), 'note': '去找了，没有找到；可以换 demo-table'},
    ]
    w(p.raw / 'index.json', json.dumps(sorted(index, key=lambda e: e['id']), indent=2, ensure_ascii=False) + '\n')

    # ---- the initial plugins (before init: init commits them as run-0)
    pl = p.plugins
    w(pl / 'calc/package.json', PKG % ('calc', '', ''))
    w(pl / 'calc/cordis.patch.yml', mcp_row('calc-mcp', 'calc', 'http://calc_mcp:8000/mcp'))
    w(pl / 'calc/README.md', '# calc\n\nExact arithmetic: the MCP service `calc_mcp` (tools sum_numbers, mean_numbers).\n')
    w(pl / 'calc/skills/exact-arithmetic/SKILL.md', '---\nname: exact-arithmetic\ndescription: "Exact sums and means of decimal numbers: use it whenever a task asks for arithmetic on listed numbers."\n---\n\n# Exact arithmetic\n\nCall `mcp__calc__sum_numbers` or `mcp__calc__mean_numbers` with the numbers as strings. Do not add by hand.\n')
    w(pl / 'calc/back/mcp/build/Dockerfile', 'FROM python:3.12-slim\nRUN pip install --no-cache-dir "mcp>=1.2,<2" uvicorn\n')
    w(pl / 'calc/back/mcp/server.py', CALC_SERVER)
    w(pl / 'calc/back/mcp/run_service.sh', run_service('python3 /plugins/calc/back/mcp/server.py', 8000), 0o755)
    w(pl / 'calc/back/mcp/service.yml', SERVICE_YML.format(port=8000))

    w(pl / 'keyed/package.json', PKG % ('keyed', '', ''))
    w(pl / 'keyed/cordis.patch.yml', '[]\n')
    w(pl / 'keyed/README.md', '# keyed\n\nThe service `keyed_api` answers with the fingerprint of its key (GET http://keyed_api:8000/fingerprint).\n')
    w(pl / 'keyed/raw_resources.yml', '- id: demo-api-key\n  mount: true\n  note: the key keyed_api reads at /raw_resources/demo-api-key/demo_api_key\n')
    w(pl / 'keyed/back/api/build/Dockerfile', 'FROM python:3.12-slim\n')
    w(pl / 'keyed/back/api/server.py', KEYED_SERVER)
    w(pl / 'keyed/back/api/run_service.sh', run_service('python3 /plugins/keyed/back/api/server.py', 8000), 0o755)
    w(pl / 'keyed/back/api/service.yml', SERVICE_YML.format(port=8000))

    w(pl / 'textkit/package.json', PKG % ('textkit', '\n  "main": "./index.js",', ',\n  "peerDependencies": { "@deepseek-ai/dsh-tools": "*" }'))
    w(pl / 'textkit/cordis.patch.yml', '- insert:\n    - id: textkit\n      name: textkit\n      config: {}\n')
    w(pl / 'textkit/index.js', TEXTKIT_JS)
    w(pl / 'textkit/README.md', '# textkit\n\nThe session tool `text_stats`.\n')
    w(pl / 'textkit/skills/text-statistics/SKILL.md', '---\nname: text-statistics\ndescription: "Count words and find the longest word of a text file: use it for any question about the words of a text."\n---\n\n# Text statistics\n\nCall `text_stats` with the file\'s absolute path.\n')

    w(pl / 'dataset-constants/package.json', PKG % ('dataset-constants', '', ''))
    w(pl / 'dataset-constants/cordis.patch.yml', '[]\n')
    w(pl / 'dataset-constants/README.md', '# dataset-constants\n\nA table of named constants: `assets/constants.csv` (name,value).\n')
    w(pl / 'dataset-constants/raw_resources.yml', '- id: demo-table\n  mount: false\n  note: assets/constants.csv is its constants.csv\n')
    w(pl / 'dataset-constants/skills/constants-table/SKILL.md', '---\nname: constants-table\ndescription: "Look up a named constant: use it when a task asks for the value of a named constant."\n---\n\n# The constants table\n\n`/plugins/dataset-constants/assets/constants.csv` has a line `name,value` for each constant.\n')
    w(pl / 'dataset-constants/assets/constants.csv', constants)

    w(pl / 'ghost/package.json', PKG % ('ghost', '', ''))
    w(pl / 'ghost/cordis.patch.yml', '[]\n')
    w(pl / 'ghost/skills/ghost-skill/SKILL.md', '---\nname: ghost-skill\ndescription: "A skill no task needs (engine test)."\n---\n\nNothing.\n')

    # blobs: the service images, and the dataset's table
    p.blobs.mkdir(parents=True, exist_ok=True)

    def blob(path: Path, src: Path | None = None) -> None:
        if src is not None:
            shutil.copyfile(src, path)
        name = aerules.blob_name(path)
        if not (p.blobs / name).exists():
            shutil.move(str(path), str(p.blobs / name))
        else:
            path.unlink()
        path.symlink_to(aerules.blob_link(path, pl, name))
    for svc_dir in (pl / 'calc/back/mcp', pl / 'keyed/back/api'):
        blob(svc_dir / aerules.SERVICE_IMAGE, tar)
    blob(pl / 'dataset-constants/assets/constants.csv')

    os.environ['AE_MODELS'] = str(p.reproduce / 'init/models.yml')
    init_process(PID, 'deepseek/deepseek-flash', 'deepseek/deepseek-flash')

    # ---- the static plugin that is the model
    st = p.static / 'scripted-llm'
    w(st / 'README.md', '# static_scripted-llm\n\nThe engine test\'s model: the service `static_scripted-llm_llm` answers every session from a script.\n')
    w(st / '.gitignore', f'{aerules.SERVICE_IMAGE}\n')
    w(st / 'back/llm/build/Dockerfile', 'FROM python:3.12-slim\n')
    shutil.copyfile(Path(__file__).resolve().parent / 'scripted_llm/server.py', st / 'back/llm/server.py')
    scripts = {**engine_test_scripts.SCRIPTS, **{f'task/{t}': engine_test_scripts.BULK for t in BULK}}
    w(st / 'back/llm/scripts.json', json.dumps(scripts, indent=1) + '\n')
    w(st / 'back/llm/run_service.sh', run_service(
        'python3 /static-plugins/scripted-llm/back/llm/server.py /static-plugins/scripted-llm/back/llm/scripts.json 8000', 8000), 0o755)
    w(st / 'back/llm/service.yml', SERVICE_YML.format(port=8000))
    shutil.copyfile(tar, st / 'back/llm' / aerules.SERVICE_IMAGE)
    gitx.init_repo(st, 'static_scripted-llm (engine test)')

    # ---- tasks
    task(p, 'task_arith_sum-csv', task_md='# Sum\n\nAdd the numbers of `/task/numbers.csv` exactly. Write the sum, and nothing else, to `answer.txt` in your working directory.\n',
         files={'numbers.csv': '1.25\n2.5\n-0.75\n10\n'}, verify={'verify_last.sh': verify_file('answer.txt', '13', summary=True), 'expected.txt': '13\n'})
    task(p, 'task_text_word-count', task_md='# Words\n\nCount the words of `/task/text.txt` and find its longest word. Write `{"words": <n>, "longest_word": "<word>"}` to `answer.json` in your working directory.\n',
         files={'text.txt': 'The quick brown fox jumps over the lazy dog\n'},
         verify={'expected.txt': '{"words":9,"longest_word":"jumps"}\n', 'verify_last.sh': '''#!/bin/sh
# engine test: a task that is scored: half for the number of words, half for the longest word (a reward from 0 to 1)
mkdir -p "$AE_VERIFY_LAST"
/usr/bin/python3 - "$AE_WORKDIR/answer.json" "$AE_VERIFY_LAST/result.json" "$AE_TASK_ID" <<'PY'
import json, sys
try:
    got = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    got = {}
want = json.load(open('expected.txt'))
score = sum(0.5 for k in want if isinstance(got, dict) and got.get(k) == want[k])
json.dump({'score': score, 'environment_reward': score, 'task': sys.argv[3]}, open(sys.argv[2], 'w'))
PY
'''})
    task(p, 'task_shell_whoami', task_md='# Who am I\n\nWrite your user name to `whoami.txt` in your working directory.\n',
         engine='allow: [curl]\n', patch='static_ae-session:\n  task:\n    headless:\n      maxSteps: 40\n',
         verify={'verify_last.sh': '''#!/bin/sh
# engine test: the session's own name, and what root sees here (its view holds this task and nothing else)
mkdir -p "$AE_VERIFY_LAST"
name=$(cat "$AE_WORKDIR/whoami.txt" 2>/dev/null)
case "$name" in task-*) score=1 ;; *) score=0 ;; esac
{ echo "id=$(id -un)"; echo "ls_root=$(ls / | tr '\\n' ' ')"; echo "ls_runs_data=$(find /runs-data -maxdepth 4 | sort | tr '\\n' ' ')";
  echo "ls_tasks=$(ls /tasks 2>&1 | tr '\\n' ' ')"; echo "ls_plugins=$(ls /plugins 2>&1 | tr '\\n' ' ')";
  echo "events=$(ae-transcript "$AE_DSH_HOME" --json | wc -l)"; echo "pwd=$(pwd)"; echo "verify_files=$(ls | tr '\\n' ' ')"; } > "$AE_VERIFY_LAST/root-view.txt" 2>&1
printf '{"score": %s, "environment_reward": %s, "task": "%s"}\\n' "$score" "$score" "$AE_TASK_ID" > "$AE_VERIFY_LAST/result.json"
'''})
    task(p, 'task_shop_basket-total', task_md='# Basket\n\nAsk the shop (your tool `mcp__shop__price`) for the price of an apple and of a pear. Write their total to `total.txt` in your working directory.\n',
         patch='static_ae-session:\n  task:\n    mcp:\n      url: http://shop:8001/mcp\n      serverName: shop\n',
         verify={'prices.json': json.dumps({'apple': '1.25', 'pear': '2.50'}) + '\n', 'expected.txt': '3.75\n',
                 'verify_last.sh': '''#!/bin/sh
# engine test: the total, and that the task's own service was asked (its log in /out; root reaches the service itself)
mkdir -p "$AE_VERIFY_LAST"
calls=$(wc -l < "$AE_SERVICES_OUT/shop/calls.jsonl" 2>/dev/null || echo 0)
ssh shop 'id -un; wc -l < /out/calls.jsonl' > "$AE_VERIFY_LAST/ssh-shop.txt" 2>&1
if [ "$(tr -d ' \\n' < "$AE_WORKDIR/total.txt" 2>/dev/null)" = "3.75" ] && [ "$calls" -ge 2 ]; then score=1; else score=0; fi
printf '{"score": %s, "environment_reward": %s, "task": "%s", "calls": %s}\\n' "$score" "$score" "$AE_TASK_ID" "$calls" > "$AE_VERIFY_LAST/result.json"
'''},
         back={'shop': {'build/Dockerfile': 'FROM python:3.12-slim\nRUN pip install --no-cache-dir "mcp>=1.2,<2" uvicorn\n',
                        'server.py': SHOP_SERVER, 'run_service.sh': run_service('python3 /taskdir/back/shop/server.py', 8001),
                        'service.yml': SERVICE_YML.format(port=8001)}}, tar=tar)
    # the validate tasks: what a session gets on them depends on the checkpoint
    task(p, 'task_val_v-plugins', task_md='# The plugins\n\nWrite the names of the directories of `/plugins`, one a line, to `plugins.txt` in your working directory.\n',
         verify={'verify_last.sh': '''#!/bin/sh
# engine test: 1 when the plugin wordstats is among them, else 0.25
mkdir -p "$AE_VERIFY_LAST"
if grep -qx wordstats "$AE_WORKDIR/plugins.txt" 2>/dev/null; then r=1; else r=0.25; fi
printf '{"environment_reward": %s, "task": "%s", "plugins": "%s"}\\n' "$r" "$AE_TASK_ID" "$(tr '\\n' ' ' < "$AE_WORKDIR/plugins.txt" 2>/dev/null)" > "$AE_VERIFY_LAST/result.json"
'''})
    task(p, 'task_val_v-constant', task_md='# A constant, held out\n\nWrite the value of the constant named `answer` to `answer.txt` in your working directory. It is a table that few have seen.\n',
         verify={'verify_last.sh': verify_file('answer.txt', '42', summary=True), 'expected.txt': '42\n'})
    task(p, 'task_arith_mean-csv', task_md='# Mean\n\nCompute the exact mean of the numbers of `/task/numbers.csv`. Write it to `answer.txt` in your working directory.\n',
         files={'numbers.csv': '2\n4\n9\n'}, verify={'verify_last.sh': verify_file('answer.txt', '5'), 'expected.txt': '5\n'})
    task(p, 'task_data_constant', task_md='# A constant\n\nWrite the value of the constant named `answer` to `answer.txt` in your working directory.\n',
         verify={'verify_last.sh': verify_file('answer.txt', '42'), 'expected.txt': '42\n'})
    task(p, 'task_limits_tiny', task_md='# Three files\n\nWrite `one.txt`, `two.txt` and `three.txt` to your working directory, one command each.\n',
         patch='static_ae-session:\n  task:\n    headless:\n      maxSteps: 2\n',
         verify={'verify_last.sh': '''#!/bin/sh
mkdir -p "$AE_VERIFY_LAST"
n=$(ls "$AE_WORKDIR" | grep -c '\\.txt$')
s=$([ "$n" = 3 ] && echo 1 || echo 0)
printf '{"score": %s, "environment_reward": %s, "files": %s}\\n' "$s" "$s" "$n" > "$AE_VERIFY_LAST/result.json"
'''})
    task(p, 'task_verify_broken', task_md='# Fine\n\nWrite `fine` to `answer.txt` in your working directory.\n',
         verify={'verify_last.sh': '#!/bin/sh\necho "this verification is broken on purpose" >&2\nexit 3\n'})
    task(p, 'task_tools_no-shell', task_md='# No shell\n\nWrite a line to `answer.txt` in your working directory.\n',
         engine='native_tools: [files]\n', verify={'verify_last.sh': verify_file('answer.txt', 'noshellhere'), 'expected.txt': 'no shell here\n'})
    task(p, 'task_docker_info', task_md='# Docker\n\nWrite the version of your docker daemon to `docker.txt` in your working directory.\n',
         engine='allow: [docker]\n',
         verify={'verify_last.sh': '''#!/bin/sh
mkdir -p "$AE_VERIFY_LAST"
if grep -q 'rootless' "$AE_WORKDIR/docker.txt" 2>/dev/null; then score=1; else score=0; fi
printf '{"score": %s, "environment_reward": %s}\\n' "$score" "$score" > "$AE_VERIFY_LAST/result.json"
'''})
    task(p, 'task_flaky_provider', task_md='# Ok\n\nWrite `ok` to `answer.txt` in your working directory.\n',
         verify={'verify_last.sh': verify_file('answer.txt', 'ok'), 'expected.txt': 'ok\n'})

    # a task a person does with the session, in a browser (run-4: run_engine_test.sh plays the person)
    task(p, 'task_web_person', task_md='# With a person\n\nA person tells you what to write to `answer.txt` in your working directory.\n',
         engine='profile: web\n',
         verify={'verify_last.sh': verify_file('answer.txt', 'from the person'), 'expected.txt': 'from the person\n'})

    # run-6's batch: as many tasks as the host has task users, each of them the same small thing
    for tid in BULK:
        task(p, tid, task_md='# Ok\n\nWrite `ok` to `answer.txt` in your working directory.\n',
             verify={'verify_last.sh': verify_file('answer.txt', 'ok'), 'expected.txt': 'ok\n'})

    # run-8: two tasks one after the other on the one network slot of the run; the first has a service of its own
    shop = {'build/Dockerfile': 'FROM python:3.12-slim\nRUN pip install --no-cache-dir "mcp>=1.2,<2" uvicorn\n',
            'server.py': SHOP_SERVER, 'run_service.sh': run_service('python3 /taskdir/back/shop/server.py', 8001),
            'service.yml': SERVICE_YML.format(port=8001)}
    task(p, 'task_lan_shop', task_md='# Your own service\n\nReach your shop at `http://shop:8001/mcp`, then write `ok` to `answer.txt` in your working directory.\n',
         engine='allow: [curl]\n', verify={'verify_last.sh': verify_file('answer.txt', 'ok'), 'expected.txt': 'ok\n',
                                           'prices.json': json.dumps({'apple': '1.25', 'pear': '2.50'}) + '\n'},
         back={'shop': shop}, tar=tar)
    task(p, 'task_lan_after', task_md='# Your network\n\nLook at your network, then write `ok` to `answer.txt` in your working directory.\n',
         engine='allow: [curl]\n', verify={'verify_last.sh': verify_file('answer.txt', 'ok'), 'expected.txt': 'ok\n'})

    # run-9: what a task's verify_last reads of the raw resources (task.engine.yml verify_raw_resources)
    look = '# Look\n\nSay whether you see `/raw_resources`: write `seen` or `unseen` to `answer.txt` in your working directory.\n'
    task(p, 'task_judge_with-key', task_md=look, engine='verify_raw_resources: [demo-judge-key]\njudge: openai/judge-1,low\n',
         verify={'verify_last.sh': VERIFY_WITH_KEY.format(sha=hashlib.sha256((JUDGE_KEY + '\n').encode()).hexdigest())})
    task(p, 'task_judge_without', task_md=look, verify={'verify_last.sh': VERIFY_WITHOUT})

    # run-10: two tasks that start together and need the same image for a service of their own (r2's G39)
    twin = {'build/Dockerfile': 'FROM python:3.12-slim\n', 'index.html': 'twin\n',
            'run_service.sh': run_service('python3 -m http.server 8001 --directory /taskdir/back/twin', 8001),
            'service.yml': SERVICE_YML.format(port=8001)}
    for t in ('task_twin_a', 'task_twin_b'):
        task(p, t, task_md='# Your own service\n\nReach your service at `http://twin:8001/`, then write `ok` to `answer.txt` in your working directory.\n',
             engine='allow: [curl]\n', verify={'verify_last.sh': verify_file('answer.txt', 'ok'), 'expected.txt': 'ok\n'},
             back={'twin': twin}, tar=tar)
    # run-11: a task whose own service does not start (r2's G40)
    task(p, 'task_broken_service', task_md='# Ok\n\nWrite `ok` to `answer.txt` in your working directory.\n',
         verify={'verify_last.sh': verify_file('answer.txt', 'ok'), 'expected.txt': 'ok\n'},
         back={'broken': {'build/Dockerfile': 'FROM python:3.12-slim\n',
                          'run_service.sh': '#!/bin/sh\necho "this service does not start, on purpose" >&2\nexit 1\n',
                          'service.yml': SERVICE_YML.format(port=8001)}}, tar=tar)

    # ---- the runs' scripts
    for run_id in ('run-1', 'run-2', 'run-3', 'run-4', 'run-5', 'run-6', 'run-7', 'run-8', 'run-9', 'run-10', 'run-11',
                   'run-12', 'run-13'):
        w(p.reproduce / run_id / 'verifications/report_verification.sh', REPORT, 0o755)
        w(p.reproduce / run_id / 'verifications/select_validation.sh', SELECT, 0o755)
        w(p.reproduce / run_id / 'verifications/compare_verification.sh', COMPARE, 0o755)
    # what names where run-1's tasks come from: the outer proposer's gate reads it, and no session
    w(p.reproduce / 'run-1/verifications/forbidden_terms.txt', f'# engine test\n{engine_test_scripts.SOURCE}\n')
    # run-7 is about --redo: its checkpoint is as good as the frontier, and the frontier stays where the other runs left it
    w(p.reproduce / 'run-7/verifications/compare_verification.sh', COMPARE.replace(
        '+ when the candidate is at least as good.', '+ when the candidate is better.').replace('>=', '>'), 0o755)
    w(p.reproduce / 'init/init.sh', '#!/bin/sh\n# engine test: made by engine/tests/make_engine_test.py\n'
      + (f'# its large directories are links to {SHARED}/{PID}_*\nAE_TEST_SHARED={SHARED} ' if SHARED else '')
      + f'python3 {Path(__file__).resolve()} --force\n', 0o755)
    print(f'{p.dir}: {len(EVOLVE)} evolve tasks and run-6\'s batch of {len(BULK)}, {len(VALIDATE)} validate tasks, {len(EVALUATE)} evaluate tasks; '
          f'frontier {p.frontier()[:12]}')


if __name__ == '__main__':
    os.environ.setdefault('AE_NOTIFY_WEBHOOK', 'off')
    main()
