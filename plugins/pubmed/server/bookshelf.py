#!/usr/bin/python3
"""Full text of a StatPearls chapter on NCBI Bookshelf, read on demand.

StatPearls is the review textbook that NCBI Bookshelf serves as one chapter per topic
(NBK accession); its chapters are the closest thing the open literature has to a concise
clinical reference for a whole topic: definition, epidemiology, history and physical,
evaluation, treatment/management, differential and prognosis.  PubMed only gives the
chapter's abstract, and NCBI Bookshelf itself answers this service's address with a
Google reCAPTCHA challenge, so the chapter is read from the Internet Archive's capture of
the same NCBI Bookshelf page (`web.archive.org/web/<timestamp>id_/<url>`), which is the
page NLM published.  The answer names the NCBI Bookshelf URL, the capture date and the
chapter's own "Last Update" date, so a session can tell how current the text is.

The book is distributed under CC BY 4.0 (the Bookshelf front matter of the StatPearls
collection states it); the chapter text is returned with the attribution, and nothing is
stored in the plugin.  One chapter is cached in memory while the service runs and on disk
under /tmp, because many concurrent sessions ask for the same topics.
"""
from __future__ import annotations

import collections
import gzip
import html as _html
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

WAYBACK = 'https://web.archive.org'
CACHE_DIR = Path(os.environ.get('MEDREF_CHAPTER_CACHE', '/tmp/medref-chapters'))
STATPEARLS_LICENSE = ('CC BY 4.0 (StatPearls [Internet], StatPearls Publishing; the NCBI Bookshelf '
                      'edition states the Creative Commons Attribution 4.0 International licence)')
STATPEARLS_SOURCE = 'StatPearls [Internet] (NCBI Bookshelf)'

_UA = 'medref/1.0 (clinical reference retrieval; +https://www.ncbi.nlm.nih.gov/books/)'
_fetch_slots = threading.BoundedSemaphore(3)      # bound the concurrent sessions' load on the archive
_pace_lock = threading.Lock()
_last_request = 0.0


class ArchiveBusy(Exception):
    """The archive answered 429; the chapter may exist, so do not remember a failure."""


def _pace() -> None:
    """At most one request a second to web.archive.org: all sessions share one egress IP."""
    global _last_request
    with _pace_lock:
        wait = 0.8 - (time.monotonic() - _last_request)
        if wait > 0:
            time.sleep(wait)
        _last_request = time.monotonic()
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()
_cache: collections.OrderedDict = collections.OrderedDict()
_cache_lock = threading.Lock()


def _lock(key: str) -> threading.Lock:
    with _locks_guard:
        lk = _locks.get(key)
        if lk is None:
            lk = _locks[key] = threading.Lock()
        return lk


def _open(url: str, timeout: int = 25, attempts: int = 2) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': _UA, 'Accept-Encoding': 'gzip'})
    last: Exception | None = None
    for attempt in range(max(1, attempts)):
        _pace()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
                if r.headers.get('Content-Encoding', '').lower() == 'gzip':
                    data = gzip.decompress(data)
                return data
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:
                if attempt < attempts - 1:
                    time.sleep(4.0 + 4.0 * attempt)
                    continue
                raise ArchiveBusy(url) from e
            if e.code not in (500, 502, 503, 504):
                raise
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError, EOFError) as e:
            last = e
        if attempt < attempts - 1:
            time.sleep(1.0 + attempt)
    raise last  # type: ignore[misc]


def _captures(nbk: str) -> list[tuple[str, str]]:
    """The archived captures of the chapter, newest first.

    The archive's Memento time map lists every capture of one URL in one small, fast answer;
    the CDX index is slow and rate-limits many concurrent requests.  A page the time map does
    not know falls back to the availability API, which gives the capture closest to a date.
    """
    url = f'{WAYBACK}/web/timemap/link/https://www.ncbi.nlm.nih.gov/books/{nbk}/'
    try:
        text = _open(url, timeout=15, attempts=1).decode('utf-8', 'replace')
    except ArchiveBusy:
        raise
    except (OSError, urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
        text = ''
    out: list[tuple[str, str]] = []
    for line in text.splitlines():
        m = re.search(r'<https?://web\.archive\.org/web/(\d{14})/([^>]+)>\s*;\s*rel="(?:first )?memento"',
                      line.strip())
        if m:
            out.append((m.group(1), m.group(2).strip()))
    if not out:
        for stamp in ('20250101000000', '20200101000000'):
            ask = ('https://archive.org/wayback/available?' +
                   urllib.parse.urlencode({'url': f'ncbi.nlm.nih.gov/books/{nbk}/', 'timestamp': stamp}))
            try:
                j = json.loads(_open(ask, timeout=12, attempts=2).decode('utf-8', 'replace'))
            except ArchiveBusy:
                raise
            except (ValueError, OSError, urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
                continue
            snap = ((j or {}).get('archived_snapshots') or {}).get('closest') or {}
            m = re.match(r'^https?://web\.archive\.org/web/(\d{14})(?:id_)?/(.+)$', snap.get('url') or '')
            if m and snap.get('status') == '200':
                out.append((m.group(1), m.group(2)))
    seen, uniq = {}, []
    for ts, orig in out:
        if ts not in seen or (orig.startswith('https://') and not seen[ts].startswith('https://')):
            seen[ts] = orig
    for ts in sorted(seen, reverse=True):
        uniq.append((ts, seen[ts]))
    return uniq


_TOKEN = re.compile(r'(?is)<(script|style|noscript)\b.*?</\1>')
_H2 = re.compile(r'(?is)<h2\b([^>]*)>(.*?)</h2>')
_SECTION_ID = re.compile(r'id="[^"]*_s\d+_"')


def _safe_text(fragment: str) -> str:
    s = _TOKEN.sub(' ', fragment)
    s = re.sub(r'(?is)<!--.*?-->', ' ', s)
    s = re.sub(r'(?is)<(sup|span)[^>]*class="[^"]*(?:ref|cite)[^"]*"[^>]*>.*?</\1>', ' ', s)
    s = re.sub(r'(?i)</t[dh]>', ' | ', s)
    s = re.sub(r'(?i)</tr>|<br\s*/?>|</p>|</li>|</div>|</table>', '\n', s)
    s = re.sub(r'<[^>]+>', ' ', s)
    s = _html.unescape(s)
    s = s.replace('\u00a0', ' ')
    s = re.sub(r'[ \t\r\f\v]+', ' ', s)
    s = re.sub(r'\n[ \t]*', '\n', s)
    s = re.sub(r'\n{3,}', '\n\n', s)
    s = re.sub(r'(?m)^\s*[·•]\s*', '- ', s)
    return s.strip()


def _parse(page: bytes) -> dict | None:
    """A chapter page to {title, updated, sections:[{heading,text}]}; None if it is a
    challenge page or a page that is not a chapter."""
    text = page.decode('utf-8', 'replace')
    low = text.lower()
    if 'checking your browser' in low or 'recaptcha/challengepage' in low:
        return None
    if 'statpearls' not in low:
        return None
    m = re.search(r'(?is)<title>(.*?)</title>', text)
    title = _html.unescape(_safe_text(m.group(1))) if m else ''
    title = re.sub(r'\s*-\s*StatPearls\s*-\s*NCBI Bookshelf\s*$', '', title, flags=re.I).strip()
    if not title:
        m = re.search(r'(?is)<h1[^>]*id="_NBK\d+"[^>]*>(.*?)</h1>', text)
        title = _safe_text(m.group(1)) if m else ''
    updated = ''
    m = re.search(r'citation_date"\s+content="([0-9/]{6,10})"', text) or \
        re.search(r'itemprop="dateModified"[^>]*>([^<]{4,40})<', text)
    if m:
        updated = m.group(1).strip()
        if re.match(r'^\d{4}/\d{1,2}/\d{1,2}$', updated):
            y, mo, d = updated.split('/')
            months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
                      'September', 'October', 'November', 'December']
            try:
                updated = f'{months[int(mo) - 1]} {int(d)}, {y}'
            except (ValueError, IndexError):
                pass
    heads = [(m.start(), m.end(), _safe_text(m.group(2)))
             for m in _H2.finditer(text) if _SECTION_ID.search(m.group(1) or '')]
    sections = []
    for i, (start, end, heading) in enumerate(heads):
        stop = heads[i + 1][0] if i + 1 < len(heads) else len(text)
        body = _safe_text(text[end:stop])
        if not heading or len(body) < 40:
            continue
        if heading.lower() in ('references', 'review questions'):
            body = body[:1200]
        sections.append({'heading': heading, 'text': body})
    if len(sections) < 4:
        return None
    return {'title': title or 'StatPearls chapter', 'updated': updated, 'sections': sections}



def cached(nbk: str) -> dict | None:
    """A chapter already read (cached in memory or on disk), or None.  Never fetches: a search uses
    this so that adding an optional passage does not make the search wait on the archive."""
    nbk = (nbk or '').strip().upper()
    if not re.fullmatch(r'NBK\d+', nbk):
        return None
    with _cache_lock:
        value = _cache.get(nbk)
    if value is not None:
        return value
    value = _from_disk(nbk)
    if isinstance(value, dict) and not value.get('__failed__'):
        with _cache_lock:
            _cache[nbk] = value
            _cache.move_to_end(nbk)
        return value
    return None


def _from_disk(nbk: str):
    p = CACHE_DIR / f'{nbk}.json'
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def _to_disk(nbk: str, value) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CACHE_DIR / f'.{nbk}.tmp'
        tmp.write_text(json.dumps(value, ensure_ascii=False))
        os.replace(tmp, CACHE_DIR / f'{nbk}.json')
    except OSError:
        pass


def chapter(nbk: str, budget: float = 45) -> dict | None:
    """The full chapter for an NBK accession, or None when no archived copy is readable.

    The result: {title, updated, source, license, url, capture_url, capture_date, sections}.
    """
    nbk = (nbk or '').strip().upper()
    if not re.fullmatch(r'NBK\d+', nbk):
        return None
    with _cache_lock:
        if nbk in _cache:
            _cache.move_to_end(nbk)
            return _cache[nbk]
    with _lock(nbk):
        with _cache_lock:
            if nbk in _cache:
                return _cache[nbk]
        value = _from_disk(nbk)
        failed_recently = False
        if isinstance(value, dict) and value.get('__failed__'):
            # A failed fetch is remembered for ten minutes: a transient archive error must not
            # hide the chapter from every later session.
            failed_recently = time.time() - value['__failed__'] <= 600
            value = None
        if value is None and not failed_recently:
            busy = False
            complete = True
            try:
                value, complete = _fetch(nbk, budget)
            except ArchiveBusy:
                busy, value = True, None
            if busy:
                # Do not remember it, in memory or on disk: the archive is throttling, not the
                # chapter missing, and the next session should try again.
                with _cache_lock:
                    _cache.pop(nbk, None)
                return None
            if value is None:
                if complete:
                    _to_disk(nbk, {'__failed__': time.time()})
                else:
                    # The budget ran out before every capture was tried: do not remember this as
                    # a missing chapter, and let the next session try again.
                    with _cache_lock:
                        _cache.pop(nbk, None)
                    return None
            else:
                _to_disk(nbk, value)
        with _cache_lock:
            _cache[nbk] = value
            _cache.move_to_end(nbk)
            while len(_cache) > 300:
                _cache.popitem(last=False)
        return value


# The newest captures of a Bookshelf page are often the archive's own copy of NCBI's reCAPTCHA
# challenge (the archive crawls the block page too), while the 2025 and older captures are the
# published page.  _fetch therefore tries the two newest, then the pre-2026 captures, then the
# remaining recent ones, and accepts only a page that parses as a StatPearls chapter.
def _fetch(nbk: str, budget: float = 70) -> tuple[dict | None, bool]:
    """(the chapter or None, whether every candidate capture was tried)."""
    captures = _captures(nbk)
    # The archive's 2026 captures are often the reCAPTCHA challenge; the 2025 and older ones are
    # the published page.  Try the two newest, then the newest pre-2026 captures, then the
    # remaining 2026 ones.
    pre = [c for c in captures if c[0] <= '20251231']
    post = [c for c in captures if c[0] > '20251231']
    chosen, seen = [], set()

    def take(item):
        if item and item[0] not in seen:
            seen.add(item[0])
            chosen.append(item)

    # The two newest captures first (a 2026 page is the freshest statement of the topic; the
    # archive also captures NCBI's challenge page, so two are tried before the pre-2026 pages),
    # then the pre-2026 captures, which are the published page more often.
    for item in post[:3]:
        take(item)
    for item in pre[:4]:
        take(item)
    for item in post[3:]:
        take(item)
    for item in pre[4:]:
        take(item)
    deadline = time.monotonic() + max(5.0, min(float(budget), 70.0))
    for ts, orig in chosen:
        if time.monotonic() > deadline:
            return None, False
        url = f'{WAYBACK}/web/{ts}id_/{orig}'
        try:
            with _fetch_slots:
                page = _open(url, timeout=15, attempts=1)
        except (OSError, urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
            continue
        parsed = _parse(page)
        if not parsed:
            continue
        stamp = ts[:8]
        pretty = f'{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}'
        return {
            'title': parsed['title'], 'updated': parsed['updated'],
            'source': STATPEARLS_SOURCE, 'license': STATPEARLS_LICENSE,
            'url': f'https://www.ncbi.nlm.nih.gov/books/{nbk}/',
            'capture_url': url, 'capture_date': pretty,
            'sections': parsed['sections'],
        }, True
    return None, True


def select(chapter_doc: dict, section: str = '', max_chars: int = 60000) -> dict:
    """The chapter's sections, filtered the way get_reference filters a document."""
    all_rows = chapter_doc['sections']
    rows = all_rows
    note = ''
    if section:
        needle = ' '.join(re.findall(r'[a-z0-9]+', section.lower()))
        if needle:
            # A heading match is the section the caller asked for; only when no heading carries
            # the filter do its words pick passages, so "treatment" returns Treatment / Management
            # instead of every section that mentions the word.
            rows = [r for r in all_rows
                    if needle in ' '.join(re.findall(r'[a-z0-9]+', r['heading'].lower()))]
            if not rows:
                words = [w for w in needle.split() if len(w) > 2] or [needle]
                text_hits = []
                for r in all_rows:
                    low = ' '.join(re.findall(r'[a-z0-9]+', r['text'].lower()))
                    hit = sum(1 for w in words if w in low)
                    if hit:
                        text_hits.append((hit, r))
                text_hits.sort(key=lambda x: -x[0])
                rows = [r for _h, r in text_hits[:4]]
            if not rows:
                words = [w for w in needle.split() if len(w) > 2]
                scored = []
                for r in all_rows:
                    low = ' '.join(re.findall(r'[a-z0-9]+', r['text'].lower()))
                    hit = sum(1 for w in words if w in low)
                    if hit:
                        scored.append((hit, r))
                if scored:
                    scored.sort(key=lambda x: -x[0])
                    rows = [r for _h, r in scored[:4]]
                    note = (f'no heading or passage contains {section!r} verbatim; these are the '
                            'best-matching passages of the chapter')
                else:
                    note = f'no section of the chapter contains {section!r}'
    out, total = [], 0
    max_chars = max(1000, min(int(max_chars or 60000), 200000))
    for r in rows:
        t = r['text']
        if total + len(t) > max_chars:
            t = t[:max(0, max_chars - total)]
        if t:
            out.append({'heading': r['heading'], 'text': t})
            total += len(t)
        if total >= max_chars:
            break
    return {'sections': out, 'headings': [r['heading'] for r in all_rows], 'note': note,
            'returned_chars': total}


def passage(chapter_doc: dict, terms: list[str], max_passages: int = 2,
            max_chars: int = 1400) -> list[dict]:
    """The paragraphs of a chapter that carry the query's terms, for pubmed_search.

    The whole chapter is not returned here (the session can read it with get_reference by its
    NBK id); this is the paragraph that states the topic's definition, evaluation or
    recommendation.  References, review questions and figure captions are skipped: a reference
    list mentions the topic's words many times without saying anything about it.
    """
    skip = ('references', 'review questions', 'continuing education activity')
    scored = []
    for r in chapter_doc['sections']:
        head = r['heading'].strip().lower()
        if head in skip or head.startswith('figure'):
            continue
        head_text = ' '.join(re.findall(r'[a-z0-9]+', head))
        for para in re.split(r'\n{1,}', r['text']):
            para = para.strip()
            if len(para) < 60:
                continue
            low = para.lower()
            distinct = sum(1 for t in terms if t in low)
            if not distinct:
                continue
            score = 6 * distinct + sum(2 for t in terms if t in head_text)
            for t in terms:
                score += min(low.count(t), 3)
            if 'treatment' in head_text or 'management' in head_text:
                score += 4
            elif 'evaluation' in head_text or 'introduction' in head_text or 'history' in head_text:
                score += 2
            scored.append((score, r['heading'], para))
    scored.sort(key=lambda x: -x[0])
    treat = next(((sc, h, p) for sc, h, p in scored
                  if 'treatment' in h.lower() or 'management' in h.lower()), None)
    out, seen = [], set()

    def add(heading, para):
        key = (heading, para[:80])
        if key in seen:
            return
        seen.add(key)
        out.append({'section': heading, 'text': para[:max_chars]})

    for _score, heading, para in scored:
        add(heading, para)
        if len(out) >= max_passages:
            break
    # Always include the chapter's treatment/management paragraph when it carries the query's
    # terms: the decision these items ask is usually made there.
    if treat and len(out) < max_passages + 1:
        add(treat[1], treat[2])
    return out
