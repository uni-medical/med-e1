#!/usr/bin/python3
"""The person of a web task session, for the engine's end-to-end test: what someone does in the browser, done over
the same API the browser uses.

  web_person.py <the address the engine printed> [--say <text>] [--wait-for <file>] [--no-finish]

It opens the address (the token in it gives a cookie), starts a session, says one thing to it, waits until the file
it asked for is there, and types /finish. It prints one JSON object: what happened at each of these.
"""
import argparse
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path


class Person:
    def __init__(self, url: str):
        self.root = url.split('?', 1)[0].rstrip('/')
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.url = url

    def get(self, url: str, opener=None) -> int:
        try:
            with (opener or self.opener).open(url, timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def rpc(self, method: str, args: dict) -> dict:
        body = json.dumps({'type': 'client-request', 'rpcId': f'rpc-{uuid.uuid4()}', 'method': method,
                           'payload': {'args': args}}).encode()
        req = urllib.request.Request(f'{self.root}/api/{method}', data=body, method='POST',
                                     headers={'content-type': 'application/json', 'origin': self.root})
        try:
            with self.opener.open(req, timeout=60) as r:
                answer = json.loads(r.read())
        except urllib.error.HTTPError as e:
            return {'ok': False, 'error': {'code': f'HTTP {e.code}', 'message': e.read().decode(errors='replace')[:300]}}
        return answer.get('result') or {'ok': False, 'error': {'message': str(answer)[:300]}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('url')
    ap.add_argument('--say')
    ap.add_argument('--wait-for', help='a file the session is to write (on this host)')
    ap.add_argument('--no-finish', action='store_true')
    a = ap.parse_args()
    p = Person(a.url)
    res: dict = {'without_token': p.get(p.root + '/', urllib.request.build_opener()), 'opened': p.get(a.url)}
    made = p.rpc('session/create', {'request': {}})
    sid = (made.get('value') or {}).get('sessionId')
    res['session'] = bool(sid) or made.get('error')
    if sid and a.say:
        said = p.rpc('session/prompt', {'request': {'requestId': f'req-{uuid.uuid4()}', 'sessionId': sid, 'mode': 'queue',
                                                    'content': [{'type': 'text', 'text': a.say}]}})
        res['said'] = bool((said.get('value') or {}).get('accepted')) or said.get('error')
        if a.wait_for:
            deadline = time.time() + 120
            while time.time() < deadline and not Path(a.wait_for).exists():
                time.sleep(0.5)
            res['written'] = Path(a.wait_for).exists()
            time.sleep(3)           # (the session ends its turn)
    if sid:
        listed = p.rpc('commands/list', {'agentId': sid})
        res['commands'] = sorted(c.get('name') for c in listed.get('value') or []) or listed.get('error')
        if not a.no_finish:
            done = p.rpc('commands/execute', {'agentId': sid, 'line': '/finish', 'submittedAttachments': []})
            res['finish'] = ((done.get('value') or {}).get('result') or {}).get('kind') or done.get('error')
    print(json.dumps(res))
    return 0


if __name__ == '__main__':
    sys.exit(main())
