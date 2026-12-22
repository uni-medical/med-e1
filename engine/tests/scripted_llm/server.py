"""A scripted stand-in for a model endpoint, for the engine's end-to-end test (tests/run_engine_test.sh).

The test process's sessions reach it instead of a model: the test's models file names it as the endpoint of
deepseek/deepseek-flash. It speaks what dsh's DeepSeek adapter speaks, the Anthropic Messages protocol (POST
.../v1/messages, streamed), and lists its model like DeepSeek's GET /models.

Nothing is decided by a model: every answer comes from a script (scripts.json), chosen by who asks and by how many
times the session has answered already.

  who asks      a task session: its system prompt opens the fixed task prompt ("You are `task-<n>`, an unprivileged
                user") and names its working directory (/runs-data/<kind>-steps/<run>/step-<idx>/task-<i>/workdir;
                a validation's: /runs-data/validate-steps/<run>/cycle-<k>/step-<n>/task-<i>/workdir).
                Which task it is, the prompt does not say (the session is told only where TASK.md is): so a task
                session's first answer here is always "read /task/TASK.md", and an engine-test TASK.md carries a
                marker, <!-- engine-test task: task_<bench>_<name> -->, which is in the conversation from then on.
                a proposer: "You are the proposer of step `step-<j>` of run `run-<i>`"; one that follows a failed
                one ("A proposer of this step worked before you") has the marker `retry`.
                the outer proposer: "You are the outer proposer of cycle `<k>` of run `run-<i>`"; one that follows
                one whose commit was refused (its first message says so) has the marker `retry`.
  scripts       {"task/<task id>/<run>/step-<idx>": [turn, ...], "task/<task id>/<run>": ..., "task/<task id>": ...,
                 "task/*": ..., "proposer/<run>/step-<j>#retry": ..., "proposer/<run>/step-<j>": ...,
                 "proposer/<run>": ..., "proposer/*": ..., "outer/<run>/cycle-<k>#retry": ...,
                 "outer/<run>/cycle-<k>": ..., "outer/*": ...}      (the first key that exists; a validation's step
                 is cycle-<k>/step-<n>)
  turn          {"tools": [{"name": "bash", "input": {...}}, ...]}   one step calling these tools, in this order
                {"text": "..."}                                      a final answer: the turn ends
                {"fail": 401}                                        the provider fails with that HTTP status (401: at
                                                                     once; 500: dsh tries again, with its backoff)
                any turn may carry "sleep": <seconds>, and "text" beside "tools"
  placeholders  in a turn's strings: {workdir} {dsh_home} {step_dir} {requests} {run} {step} {task} {user} {base}
                are the asking session's own ({base}: the commit a proposer's prompt says it starts from)

A session that has used up its script gets a final answer, "Done.". A request that names no role (dsh's own title
generation) gets a short text.

  python3 server.py <scripts.json> [port]
"""
import json
import re
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SCRIPTS: dict = json.load(open(sys.argv[1]))
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8000
LOG = '/var/log/scripted-llm.jsonl'

LISTING = {'object': 'list', 'data': [
    {'id': 'deepseek-flash', 'object': 'model', 'owned_by': 'deepseek', 'name': 'scripted (engine test)',
     'context_window': 1048576, 'max_output_tokens': 393216, 'input_modalities': ['text', 'image'],
     'output_modalities': ['text'], 'effort': {'supported_levels': ['low', 'high', 'max'], 'default_level': 'high'},
     'api_capabilities': {'anthropic_messages': {'system_prompt_update': 'in-history', 'tool_update': 'addition-only'}}}]}

TASK_USER = re.compile(r'You are `(task-\d+)`, an unprivileged user')
TASK_WORKDIR = re.compile(r'`(/runs-data/(evolve|validate|evaluate)-steps/(run-\d+)/((?:cycle-\d+/)?step-[\w-]+)/(task-\d+))/workdir/` is yours')
TASK_MARK = re.compile(r'<!-- engine-test task: (task_[\w-]+) -->')
PROPOSER = re.compile(r'You are the proposer of step `(step-[\w-]+)` of run `(run-\d+)`')
PROPOSER_DIRS = re.compile(r'`(/runs-data/evolve-steps/run-\d+/step-[\w-]+)/proposer/workdir/` is yours')
RETRY = 'A proposer of this step worked before you'
BASE = re.compile(r'the checkpoint (?:you start from|the next cycle starts from) \(([0-9a-f]{40})\)')
OUTER = re.compile(r'You are the outer proposer of cycle `(\d+)` of run `(run-\d+)`')
OUTER_DIRS = re.compile(r'`(/runs-data/validate-steps/run-\d+/cycle-\d+/outer)/workdir/` is yours')
OUTER_RETRY = 'An outer proposer of this cycle worked here before you'


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    parts = []
    for b in content or []:
        if isinstance(b, dict):
            parts.append(b.get('text') or '')
            if b.get('type') == 'tool_result':
                parts.append(text_of(b.get('content')))
    return '\n'.join(parts)


def who(req: dict) -> dict:
    """What the asking session is, from its system prompt and its conversation."""
    system = '\n'.join([text_of(req.get('system'))] + [text_of(m.get('content')) for m in req.get('messages', [])
                                                       if m.get('role') == 'system'])
    b = BASE.search(system)
    base = b.group(1) if b else ''
    m = OUTER.search(system)
    if m:
        d = OUTER_DIRS.search(system)
        home = d.group(1) if d else ''
        first = next((text_of(msg.get('content')) for msg in req.get('messages', []) if msg.get('role') == 'user'), '')
        return {'role': 'outer', 'step': f'cycle-{m.group(1)}', 'run': m.group(2), 'retry': OUTER_RETRY in first, 'user': 'proposer',
                'step_dir': home.rsplit('/', 1)[0] if home else '', 'workdir': f'{home}/workdir', 'dsh_home': f'{home}/dsh_home',
                'requests': '', 'task': '', 'base': base}
    m = PROPOSER.search(system)
    if m:
        d = PROPOSER_DIRS.search(system)
        step_dir = d.group(1) if d else ''
        return {'role': 'proposer', 'step': m.group(1), 'run': m.group(2), 'retry': RETRY in system, 'user': 'proposer',
                'step_dir': step_dir, 'workdir': f'{step_dir}/proposer/workdir', 'dsh_home': f'{step_dir}/proposer/dsh_home',
                'requests': f'{step_dir}/proposer/requests', 'task': '', 'base': base}
    u = TASK_USER.search(system)
    if u:
        w = TASK_WORKDIR.search(system)
        convo = '\n'.join(text_of(msg.get('content')) for msg in req.get('messages', []))
        t = TASK_MARK.search(convo)
        base = w.group(1) if w else ''
        return {'role': 'task', 'user': u.group(1), 'run': w.group(3) if w else '', 'step': w.group(4) if w else '',
                'task': t.group(1) if t else '', 'workdir': f'{base}/workdir', 'dsh_home': f'{base}/dsh_home',
                'step_dir': base.rsplit('/', 1)[0] if base else '', 'requests': '', 'retry': False}
    return {'role': 'other'}


def script_for(w: dict) -> tuple[str, list]:
    if w['role'] == 'task':
        keys = [f'task/{w["task"]}/{w["run"]}/{w["step"]}', f'task/{w["task"]}/{w["run"]}', f'task/{w["task"]}', 'task/*']
    else:
        role = w['role']
        keys = [f'{role}/{w["run"]}/{w["step"]}', f'{role}/{w["run"]}', f'{role}/*']
        if w.get('retry'):
            keys = [f'{k}#retry' for k in keys] + keys
    for k in keys:
        if k in SCRIPTS:
            return k, SCRIPTS[k]
    return '', []


def fill(value, w: dict):
    """A turn with the asking session's own paths put in."""
    if isinstance(value, str):
        for k in ('workdir', 'dsh_home', 'step_dir', 'requests', 'run', 'step', 'task', 'user', 'base'):
            value = value.replace('{' + k + '}', str(w.get(k, '')))
        return value
    if isinstance(value, list):
        return [fill(v, w) for v in value]
    if isinstance(value, dict):
        return {k: fill(v, w) for k, v in value.items()}
    return value


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        pass

    def _json(self, code: int, obj) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('content-type', 'application/json')
        self.send_header('content-length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.rstrip('/').endswith('/models'):
            return self._json(200, LISTING)
        return self._json(404, {'error': {'type': 'not_found', 'message': self.path}})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers.get('content-length') or 0)) or b'{}')
        if self.path.rstrip('/').endswith('/count_tokens'):
            return self._json(200, {'input_tokens': len(json.dumps(req)) // 4})
        if not self.path.rstrip('/').endswith('/messages'):
            return self._json(404, {'error': {'type': 'not_found', 'message': self.path}})
        w = who(req)
        turn_no = sum(1 for m in req.get('messages', []) if m.get('role') == 'assistant')
        offered = [t.get('name') for t in req.get('tools', [])]
        key = ''
        if w['role'] == 'other':
            turn = {'text': 'Session'}
        elif w['role'] == 'task' and turn_no == 0:
            # which task it is, is in /task/TASK.md: every task session reads that first
            turn = {'tools': [{'name': 'read', 'input': {'file_path': '/task/TASK.md'}}]} if 'read' in offered else \
                   {'tools': [{'name': 'bash', 'input': {'command': 'cat /task/TASK.md', 'description': 'read the task'}}]}
        else:
            key, script = script_for(w)
            i = turn_no - 1 if w['role'] == 'task' else turn_no
            turn = fill(script[i], w) if 0 <= i < len(script) else {'text': 'Done.'}
        try:
            with open(LOG, 'a') as f:
                f.write(json.dumps({'time': time.time(), **{k: w.get(k) for k in ('role', 'task', 'run', 'step', 'user', 'retry')},
                                    'script': key, 'turn': turn_no, 'tools_offered': offered, 'action': sorted(turn)}) + '\n')
        except OSError:
            pass
        if turn.get('sleep'):
            time.sleep(float(turn['sleep']))
        if turn.get('fail'):
            code = int(turn['fail'])
            kind = {401: 'authentication_error', 403: 'permission_error', 429: 'rate_limit_error'}.get(code, 'api_error')
            return self._json(code, {'type': 'error', 'error': {'type': kind, 'message': 'scripted provider failure'}})
        self._stream(req, turn)

    def _stream(self, req: dict, turn: dict) -> None:
        self.send_response(200)
        self.send_header('content-type', 'text/event-stream')
        self.send_header('cache-control', 'no-cache')
        self.send_header('connection', 'close')
        self.end_headers()

        def ev(kind: str, data: dict) -> None:
            self.wfile.write(f'event: {kind}\ndata: {json.dumps(data)}\n\n'.encode())
            self.wfile.flush()
        ev('message_start', {'type': 'message_start', 'message': {
            'id': f'msg_{uuid.uuid4().hex[:24]}', 'type': 'message', 'role': 'assistant', 'model': req.get('model', ''),
            'content': [], 'stop_reason': None, 'stop_sequence': None,
            'usage': {'input_tokens': len(json.dumps(req)) // 4, 'output_tokens': 1, 'cache_read_input_tokens': 0,
                      'cache_creation_input_tokens': 0}}})
        i = 0
        if turn.get('text'):
            ev('content_block_start', {'type': 'content_block_start', 'index': i, 'content_block': {'type': 'text', 'text': ''}})
            ev('content_block_delta', {'type': 'content_block_delta', 'index': i, 'delta': {'type': 'text_delta', 'text': turn['text']}})
            ev('content_block_stop', {'type': 'content_block_stop', 'index': i})
            i += 1
        for call in turn.get('tools', []):
            ev('content_block_start', {'type': 'content_block_start', 'index': i, 'content_block': {
                'type': 'tool_use', 'id': f'toolu_{uuid.uuid4().hex[:24]}', 'name': call['name'], 'input': {}}})
            ev('content_block_delta', {'type': 'content_block_delta', 'index': i, 'delta': {
                'type': 'input_json_delta', 'partial_json': json.dumps(call.get('input', {}))}})
            ev('content_block_stop', {'type': 'content_block_stop', 'index': i})
            i += 1
        ev('message_delta', {'type': 'message_delta', 'delta': {
            'stop_reason': 'tool_use' if turn.get('tools') else 'end_turn', 'stop_sequence': None},
            'usage': {'output_tokens': 20}})
        ev('message_stop', {'type': 'message_stop'})


if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', PORT), Handler).serve_forever()
