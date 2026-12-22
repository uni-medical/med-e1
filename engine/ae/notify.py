"""Telling the person: a request a proposer made of them, a run that stopped at a breakpoint.

Every notice is a line of the run's log. It also goes to the person's Lark custom bot when the process has one: the
raw resource lark-webhook (ae/rawres.py). The address is a credential: it is never logged, and a notice that cannot
be sent never fails a run. AE_NOTIFY_WEBHOOK=off in the environment sends nothing (the engine's tests); an address
there is used instead of the process's.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import rawres
from .util import log

VARIABLE = 'AE_NOTIFY_WEBHOOK'
TIMEOUT = 15
LIMIT = 3500                 # characters of one notice
SPACING = 0.4                # seconds between two notices (a custom bot takes a few a second)
RETRIES = 2
_last = 0.0


def webhook(raw_root: Path | None) -> str | None:
    if VARIABLE in os.environ:
        url = os.environ[VARIABLE].strip()
        return url if url.startswith('https://') else None
    return rawres.lark_webhook(raw_root) if raw_root is not None else None


def post(url: str, text: str, opener=urllib.request.urlopen) -> str | None:
    """Send one text message to a Lark custom bot. Returns what went wrong, or None."""
    body = json.dumps({'msg_type': 'text', 'content': {'text': text[:LIMIT]}}).encode()
    req = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json; charset=utf-8'})
    try:
        with opener(req, timeout=TIMEOUT) as r:
            raw = r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return f'HTTP {e.code}'
    except Exception as e:  # noqa: BLE001  (no network, a timeout: the address must not show)
        return type(e).__name__
    try:
        answer = json.loads(raw)
    except ValueError:
        return 'an answer that is not JSON'
    code = answer.get('code', answer.get('StatusCode', 0))
    return None if code in (0, '0') else f'refused (code {code}: {str(answer.get("msg") or answer.get("StatusMessage") or "")[:120]})'


def send(raw_root: Path | None, text: str, opener=urllib.request.urlopen, sleep=time.sleep) -> bool:
    """A notice for the person: in the log, and to their Lark bot when the process has one. True when it went out."""
    global _last
    first = text.strip().split('\n')[0]
    url = webhook(raw_root)
    if not url:
        log(f'for the person (no Lark webhook): {first}')
        return False
    problem = None
    for attempt in range(RETRIES + 1):
        wait = _last + SPACING - time.time()
        if wait > 0:
            sleep(wait)
        problem = post(url, text, opener)
        _last = time.time()
        if not problem or not problem.startswith(('refused', 'HTTP 429', 'HTTP 5')):
            break                    # sent; or no answer at all (no network): trying again only holds the run up
        if attempt < RETRIES:
            sleep(2.0 * (attempt + 1))
    if problem:
        log(f'for the person: {first} [Lark did not take it: {problem}]')
        return False
    log(f'for the person (sent to Lark): {first}')
    return True
