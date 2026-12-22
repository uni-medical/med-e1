"""medref_api core: the full-text index (search, document reads, the source catalogue), shared helpers and
the HTTP server.

The service is assembled from the installed plugins: server.py runs this file, then the Python part of every
installed medref plugin (a source's access code, a tool's route), all in one namespace, the way one module would
be.  A route is served when the plugin that registers it in ROUTE_HANDLERS is installed.
"""
from __future__ import annotations

import collections
import difflib
import json
import os
import re
import sqlite3
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DB = os.environ.get('MEDREF_DB', 'medref.sqlite')
PORT = int(os.environ.get('MEDREF_PORT', '8000'))
RAW = Path(os.environ.get('MEDREF_RAW', '/raw_resources'))
STOP = {'a', 'an', 'the', 'of', 'and', 'or', 'in', 'on', 'for', 'with', 'to', 'is', 'are', 'was', 'were',
        'what', 'which', 'who', 'how', 'does', 'do', 'this', 'that', 'these', 'those', 'be', 'by', 'as', 'at'}
# Words that name the decision, not the subject: they appear in a query ("menorrhagia treatment")
# but rarely in a document's title, so they are not required to match a title.
DECISION_WORDS = {
    'first', 'line', 'treatment', 'management', 'diagnosis', 'diagnostic', 'criteria', 'criterion',
    'guideline', 'guidelines', 'therapy', 'dose', 'dosing', 'dosage', 'risk', 'prognosis',
    'prognostic', 'definition', 'mechanism', 'pathophysiology', 'symptom', 'symptoms',
    'presentation', 'complication', 'complications', 'prevention', 'screening', 'evaluation',
    'workup', 'approach', 'recommendation', 'recommendations', 'versus', 'vs', 'compared',
    'distinction', 'differentiation', 'indication', 'indications', 'contraindication',
    'contraindications', 'interaction', 'interactions', 'adverse', 'monitoring', 'follow',
}
# Words that qualify an answer ("most common", "most likely", "which of the following") rather than
# name its subject.  A query that begins with them made title_hits take them as the subject and
# return every document titled "Most common ..." — a table carrying only the qualifiers came first
# for a query about a particular subject — and the full-text AND let the same boilerplate documents
# in.  They are kept only when the query has no subject word at all.
GENERIC_QUERY_WORDS = frozenset('''most common commonest likely best least following usually
    typically often characteristic characteristics feature features type types kind kinds pattern
    patterns entity entities disorder disorders'''.split())
# The ids sessions type for the indexed sources.  A near miss is not an error to the session: it
# names the source it meant, and the answer says which id was used.
SOURCE_ALIASES = {'uspsstf': 'uspstf', 'usps': 'uspstf', 'ahaa': 'aha', 'idse': 'idsa', 'ids': 'idsa',
                  'idsg': 'idsa', 'aacp': 'aap', 'ama': 'ama-ethics', 'cdc': 'cdc-sti', 'dsm': 'dsm5',
                  'jc': 'joint-commission', 'williams': 'williams-gyn',
                  'williams-hematology': 'williams-hem', 'hematology': 'williams-hem',
                  'ata': 'ada', 'aace': 'ada', 'diabetes': 'ada', 'psychiatry': 'apa',
                  'ua': 'aua', 'aa': 'aua',
                  'acog-guidance': 'acog', 'beers': 'criteria', 'stopp': 'criteria', 'news2': 'criteria',
                  'sepsis3': 'criteria', 'duke': 'criteria', 'jones': 'criteria', 'berlin': 'criteria'}
# A query for one of these is a request for a function another plugin owns, not a source id.
LIVE_SOURCES = {'utd': 'UpToDate', 'uptodate': 'UpToDate', 'up': 'UpToDate',
                'up-to-date': 'UpToDate', 'up_to_date': 'UpToDate',
                'dynamed': 'DynaMed', 'bmj': 'BMJ Best Practice'}
_db_lock = threading.Lock()
SLOTS = threading.BoundedSemaphore(8)  # bound CPU/memory when many concurrent sessions call at once
# The index is built with the same whitespace fold; a title read back from the index is compared
# with the title PubMed prints, so both sides need the same normalization.
_WS = re.compile(r'\s+')
def squash(s: str | None) -> str:
    return _WS.sub(' ', s or '').strip()
def db() -> sqlite3.Connection:
    c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA query_only=ON')
    c.execute('PRAGMA cache_size=-8192')
    return c
# A one-letter or one-digit term is part of the name before it: "vitamin D", "hepatitis C",
# "type 2", "factor V".  Dropped as too short, "vitamin d" became "vitamin" and the title match
# returned Vitamin C first; joined, it stays the name the source uses.
QUALIFIED_SERIES = frozenset('''vitamin hepatitis type factor interleukin apolipoprotein herpes
    influenza haemophilus covid angiotensin'''.split())
def _content_terms(q: str) -> list[str]:
    """The searchable words of a query, in order, without stop words or duplicates."""
    out: list[str] = []
    for phrase, word in re.findall(r'"([^"]+)"|([A-Za-z0-9]+)', q or ''):
        t = phrase or word
        if not t:
            continue
        if not phrase and len(t) < 2:
            if (out and t.isalnum() and out[-1].lower() in QUALIFIED_SERIES
                    and (out[-1] + ' ' + t).lower() not in (x.lower() for x in out)):
                out[-1] = out[-1] + ' ' + t
            continue
        if not phrase and t.lower() in STOP:
            continue
        if t.lower() not in (x.lower() for x in out):
            out.append(t)
    return out
def fts_query(q: str) -> str:
    """A safe FTS5 query: quoted phrases and words, ANDed; no operator injection.

    A pure qualifier ("most common", "most likely") is dropped when the query also names a subject:
    every long table titled "Most common ..." carries it, so keeping it in the AND lets boilerplate
    documents that never mention the subject's other terms match, and the ranking then puts them
    first.  With no subject word left the qualifiers are kept, so "most common" alone still works.
    """
    terms = _content_terms(q)
    specific = [t for t in terms if ' ' in t or t.lower() not in GENERIC_QUERY_WORDS]
    if specific and len(specific) < len(terms):
        terms = specific
    return ' AND '.join('"' + t.replace('"', '""') + '"' for t in terms)
def sources(c: sqlite3.Connection) -> dict[str, dict]:
    return {r['id']: dict(r) for r in c.execute('SELECT * FROM sources')}
def source_catalogue(c: sqlite3.Connection) -> dict:
    """The indexed sources with their version, licence and document count, for discovery."""
    meta = sources(c)
    counts = {r['source']: r['n'] for r in
              c.execute('SELECT source, COUNT(*) AS n FROM documents GROUP BY source')}
    out = []
    for sid, s in meta.items():
        out.append({'source': sid, 'label': s.get('label', sid), 'version': s.get('version', ''),
                    'license': s.get('license', ''), 'url': s.get('url', ''),
                    'documents': counts.get(sid, 0), 'note': s.get('note', '')})
    # PubMed is live, not indexed: listing it here is how a session discovers the literature route.
    if 'statpearls' in meta:
        for row in out:
            if row['source'] == 'statpearls':
                row['note'] = ('the full textbook is in this index: search it directly '
                               '(source=statpearls) and get_reference on the hit id; the live NBK path '
                               'in pubmed_search/get_reference serves chapters newer than the release')
    out.append({'source': 'pubmed', 'label': 'PubMed and PubMed Central (NLM)',
                'version': 'live at call time', 'license': 'NLM terms; each record states its own',
                'url': 'https://pubmed.ncbi.nlm.nih.gov/', 'documents': 0,
                'note': 'live, not in the offline index: call pubmed_search'})
    return {'sources': out,
            'note': 'pass one of these ids as the source parameter of search_medical_references to narrow a search'}
def _resolve_source_arg(s: str, meta: dict) -> str:
    """The indexed source id one source argument names; ValueError when it names none.

    A misspelt or abbreviated id is resolved to the source it names (uspsstf, idse, ahaa, aacp,
    up, utd).  UpToDate is another plugin, so its ids say which tool to call.
    """
    low = s.lower()
    if low in meta:
        return low
    if low in SOURCE_ALIASES and SOURCE_ALIASES[low] in meta:
        return SOURCE_ALIASES[low]
    if low in ('pubmed', 'pmid', 'pmc', 'literature', 'europepmc'):
        raise ValueError(f'`{s}` is a live source, not in the offline index; call pubmed_search for '
                         f'literature')
    if low in LIVE_SOURCES:
        raise ValueError(f'`{s}` is not in the medref index: {LIVE_SOURCES[low]} is served by its own '
                         f'plugin — call its tools (for UpToDate: mcp__utd__utd_search, then '
                         f'mcp__utd__utd_read)')
    # An abbreviated id ("williams", "ast", "ua") names the one source it begins with; a
    # shortened id ("id" for idsa) names the one source it occurs in.
    starts = sorted(m for m in meta if m.startswith(low))
    inside = sorted(m for m in meta if low in m)
    pick = starts[0] if len(starts) == 1 else (inside[0] if len(inside) == 1 else '')
    if pick and len(low) >= 2:
        return pick
    near = difflib.get_close_matches(low, list(meta), n=3, cutoff=0.5)
    # A misspelling the model cannot see ("idssa" for "idsa", "uspsstf" for "uspstf") is read as
    # the one source that close; a genuinely ambiguous id gets the near-match suggestion.
    # 0.7, not 0.8: a transposition in a five-letter id ("uspsc" for "uspstf") scores 0.73 and
    # is as common a typo as a doubled letter; a genuinely unknown id still has no unique match.
    close = difflib.get_close_matches(low, list(meta), n=2, cutoff=0.7)
    if len(close) == 1 and len(low) >= 3:
        return close[0]
    hint = (f' (did you mean {", ".join(near)}?)' if near else '')
    raise ValueError(f'unknown source `{s}`{hint}')
def search(c: sqlite3.Connection, q: str, source: str = '', kind: str = '', limit: int = 8) -> dict:
    if not (q or '').strip():
        return source_catalogue(c)
    fq = fts_query(q)
    if not fq:
        raise ValueError('the query has no searchable terms')
    limit = max(1, min(int(limit or 8), 25))
    meta = sources(c)
    srcs = [s.strip() for s in (source or '').split(',') if s.strip()]
    # A source argument is resolved one at a time.  When the session names several sources and
    # one of them is not in this index (it types "acog,uptodate" for a gynecology search, or puts
    # a live source in the list), the others are still searched and the answer says which was
    # not.  When none of them resolves, the query is still a clinical question: search every
    # indexed source and say plainly that the requested source was not among them, instead of
    # returning only an error.  A source id the index does not hold is a wrong argument, not a
    # reason to leave the session with no source at all (a request for `aasld` or `utd` would
    # otherwise cost a turn on the error before the session searches again).
    resolved: list[str] = []
    aliased: dict[str, str] = {}
    skipped: list[str] = []
    fallback_all = False
    for s in srcs:
        try:
            pick = _resolve_source_arg(s, meta)
        except ValueError as exc:
            skipped.append(str(exc))
            continue
        resolved.append(pick)
        if pick != s.lower():
            aliased[s] = pick
    if srcs and not resolved:
        fallback_all = True
    srcs = list(dict.fromkeys(resolved))
    where, args = ["sections_fts MATCH ?", "s.text NOT LIKE '%. . .%'", "s.text NOT LIKE '%....%'"], [fq]
    if srcs:
        where.append('d.source IN (%s)' % ','.join('?' * len(srcs))); args.extend(srcs)
    if kind:
        where.append('d.kind = ?'); args.append(kind)
    # A recommendation source should be visible for a management question.  BM25 alone lets a
    # long drug label or monograph that mentions every term outrank the guideline that answers
    # the question: measured on the committed index, the ATS/IDSA community-acquired-pneumonia
    # guideline matched every term of "treatment community acquired pneumonia" and still came
    # ninth, about 0.6 behind the first drug label, and the 2025 high-blood-pressure guideline
    # came more than 4 behind because a guideline section states its recommendation once while a
    # label repeats the drug and the indication.  A matched guideline/pathway therefore gets a
    # small prior (1.0), a policy/textbook 0.6.  A larger prior (3.0) was tried and rejected: it
    # put an NCCN neuroendocrine navigator and a mesothelioma guideline above the ACC
    # high-blood-pressure guideline for "first line treatment hypertension", because those
    # documents match the words without answering the question.  The prior only reorders
    # documents that already match: it cannot introduce a source that has no hit, and a
    # drug-specific query still returns the label first (drug_profile is the tool for a drug fact).
    kind_prior = ("(CASE d.kind WHEN 'guideline' THEN 1.0 WHEN 'pathway' THEN 1.0 "
                  "WHEN 'policy' THEN 0.6 WHEN 'textbook' THEN 0.6 ELSE 0 END) + "
                  # A guideline's appendix, evidence report or supplement repeats the topic at
                  # length and outranks the article that states the recommendation; demote it so
                  # the main article comes first and the appendix is still readable.
                  "(CASE WHEN lower(d.title) LIKE '%appendix%' OR lower(d.title) LIKE '%supplement%' "
                  "OR lower(d.title) LIKE '%evidence report%' OR lower(d.title) LIKE '%evidence table%' "
                  "THEN -0.8 ELSE 0 END)")
    # An imaging question ("which study", "CT or MRI", "initial imaging") is what the ACR
    # Appropriateness Criteria answers, but its short variants are outranked by long textbook
    # chapters that mention the same terms.  When the query names an imaging decision, give its
    # rows a prior; the source still only reorders documents that already match.
    imaging = re.search(r'\b(imaging|image|radiograph|x-?ray|ct|mri|ultrasound|sonograph|scan|'
                        r'pet|mammograph|angiograph|fluoroscop|nuclear)\b', (q or '').lower())
    if imaging:
        kind_prior += " + (CASE WHEN d.source='acr-ac' THEN 8.0 ELSE 0 END)"
    supporting = re.compile(r'(?i)appendix|supplement|evidence report|evidence table|project plan|'
                            r'public comment|disclosure|methodolog|search strateg|supplementary')
    sql = f"""SELECT s.doc_id, s.heading, snippet(sections_fts, 1, '[', ']', ' … ', 28) AS snip,
                     bm25(sections_fts, 1.0, 2.5) - ({kind_prior}) AS score
              FROM sections_fts JOIN sections s ON s.id = sections_fts.rowid
              JOIN documents d ON d.id = s.doc_id
              WHERE {' AND '.join(where)}
              ORDER BY score LIMIT ?"""
    rows = c.execute(sql, args + [limit * 12]).fetchall()
    strict_n = len(rows)
    # A long clinical query often misses a useful document by one term.  Take the AND matches
    # first, then fill the rest of the look with OR matches: the AND rows keep their priority and
    # a guideline that covers most (not all) of the query is not hidden by the strict match.  The
    # answer says how many strict matches there were, because an OR fill of unrelated documents
    # looks exactly like a real answer to a session that cannot see this SQL.
    if len(rows) < limit and ' AND ' in fq:
        orq = fq.replace(' AND ', ' OR ')
        try:
            extra = c.execute(sql.replace('ORDER BY score', 'ORDER BY score'), [orq] + args[1:] + [limit * 12]).fetchall()
        except sqlite3.Error:
            extra = []
        seen_ids = {r[0] for r in rows}
        for r in extra:
            if r[0] not in seen_ids:
                seen_ids.add(r[0])
                rows.append(r)
            if len(rows) >= limit:
                break
    broadened = len(rows) > strict_n
    hits, seen = [], set()
    # A frequency question ("most common", "most likely") is answered by the sentence that states
    # the frequency, not by a document that is merely about the subject: a query asking which type
    # of a condition is most common returned documents about the condition that never say which
    # type is most common.  When the query asks for a frequency, search the qualifier as
    # the author wrote it together with the subject words, and put those documents first; the body
    # ranking follows unchanged.
    freq = re.search(r'(?i)\b(most common|most frequent|commonest|most prevalent)\b', q or '')
    # Only when the session has not already named the source: within a chosen source the body
    # ranking is already specific, and a phrase match in another part of that source is noise.
    if freq and not srcs:
        spec = [t.lower() for t in _content_terms(q)
                if ' ' not in t and t.lower() not in GENERIC_QUERY_WORDS
                and t.lower() not in DECISION_WORDS][:4]
        if spec:
            fq2 = ' AND '.join(['"' + freq.group(1).lower() + '"'] + ['"' + t + '"' for t in spec])
            try:
                freq_rows = c.execute(sql, [fq2] + args[1:] + [6]).fetchall()
            except sqlite3.Error:
                freq_rows = []
            for r in freq_rows:
                if len([h for h in hits if h.get('frequency_statement')]) >= 3:
                    break
                d = c.execute('SELECT * FROM documents WHERE id=?', (r['doc_id'],)).fetchone()
                if not d or d['id'] in seen:
                    continue
                seen.add(d['id'])
                src = meta.get(d['source'], {})
                hits.append({
                    'id': d['id'], 'title': d['title'], 'subtitle': d['subtitle'] or '',
                    'source': d['source'], 'source_label': src.get('label', d['source']),
                    'kind': d['kind'], 'year': d['year'] or src.get('version', ''),
                    'license': src.get('license', ''), 'url': d['url'] or '',
                    'section': r['heading'], 'snippet': r['snip'], 'score': 100.0,
                    'frequency_statement': True,
                    'sections_matched': _matched_headings(c, fq2, d['id']),
                })
    # A name (a drug, a disease, a procedure) belongs to the document whose title is that name.
    # Without this, a chapter that mentions the name once in a long section outranks the chapter
    # about it, and a query whose third word is absent from the right document ("carpal tunnel
    # release") returns only documents that carry all three words in their body.  A title that
    # carries at least two of the query's terms (or the whole query when it has fewer) is placed
    # first; the body ranking follows, unchanged, for every other document.
    for r in title_hits(c, q, ','.join(srcs), kind, limit, meta):
        if r['id'] not in seen:
            seen.add(r['id'])
            hits.append(r)
    for r in rows:
        if r['doc_id'] in seen:
            continue
        seen.add(r['doc_id'])
        d = c.execute('SELECT * FROM documents WHERE id=?', (r['doc_id'],)).fetchone()
        if not d:
            continue
        src = meta.get(d['source'], {})
        hits.append({
            'id': d['id'], 'title': d['title'], 'subtitle': d['subtitle'] or '',
            'source': d['source'], 'source_label': src.get('label', d['source']),
            'kind': d['kind'], 'year': d['year'] or src.get('version', ''),
            'license': src.get('license', ''), 'url': d['url'] or '',
            'section': r['heading'], 'snippet': r['snip'], 'score': round(-r['score'], 4),
            'sections_matched': _matched_headings(c, fq, d['id']),
        })
        if len(hits) >= limit:
            break
    # A quoted phrase is a strong form of the query, but a phrase the source spells differently
    # ("disclosure of errors" against "error disclosure") or a typo in it returns nothing although
    # the words are in the source.  A session cannot tell that from a source that has no such
    # subject; search the words unquoted and say the exact phrase was not found (an empty answer
    # would otherwise cost the session a turn).
    if not hits and '"' in (q or ''):
        alt = re.sub(r'\s+', ' ', (q or '').replace('"', ' ')).strip()
        if fts_query(alt) and fts_query(alt) != fq:
            res = search(c, alt, ','.join(srcs), kind, limit)
            res['note'] = ('the exact phrase in the query is not in the index; its words were '
                           'searched without the quotes. ' + (res.get('note') or ''))
            return res
    # A kind filter answers "what sort of document", not "is the subject covered".  A session that
    # asks for kind=review over StatPearls (whose documents are kind=textbook) or kind=table over a
    # page-chunked book got no hit at all although the subject was in the index, and an empty answer
    # reads as an absent source.  When the filter alone emptied the result, search again without it
    # and say so, rather than returning nothing.
    if not hits and kind:
        res = search(c, q, ','.join(srcs), '', limit)
        kinds = c.execute('SELECT DISTINCT kind FROM documents ORDER BY kind').fetchall()
        available = ', '.join(r['kind'] for r in kinds if r['kind'])
        res['note'] = (f'no indexed document of kind {kind!r} matched this query (indexed kinds: '
                       f'{available}); the hits below are the best matches of any kind. ' +
                       (f'not searched: {"; ".join(skipped)}. ' if skipped else '') +
                       (res.get('note') or ''))
        return res
    # A source filter says where the session expects the answer, not that the subject is absent
    # from the field.  When that source has no hit, search every indexed source and say plainly
    # that the requested source did not match, so a source-specific miss is not read as a missing
    # fact (e.g. plasmacytoma searched only in astro finds nothing there).
    if not hits and srcs:
        res = search(c, q, '', kind, limit)
        res['note'] = ('no indexed document in ' + ', '.join(srcs) + ' matched this query; the '
                       'hits below are from every indexed source, so check the source line of each. '
                       + (res.get('note') or ''))
        return res
    # A guideline's appendix, evidence report, project plan or disclosure summary repeats the
    # topic at length and can outrank the article that states the recommendation.  Keep them,
    # but after the substantive documents already returned.
    hits.sort(key=lambda h: bool(supporting.search(re.sub(r'[-_]+', ' ', h.get('title') or ''))))
    note = 'snippets come from the indexed source; call get_reference with a hit id and one of sections_matched'
    if skipped:
        if fallback_all:
            note = ('the requested source is not in this index (' + '; '.join(skipped) +
                    '); the hits below are from every indexed source, so check the source line of '
                    'each hit. ' + note)
        else:
            note = ('not searched: ' + '; '.join(skipped) +
                    ' (the other requested sources were searched). ' + note)
    if aliased:
        note = ('the source id was read as ' + ', '.join(f'{k} → {v}' for k, v in aliased.items()) +
                '; ' + note)
    if broadened:
        note = (f'the strict search for every term found {strict_n} match(es); the other hits match only '
                f'some of the terms — check the passage before relying on a hit, and narrow the query '
                f'(the condition and the decision, not an option name) if none is about the subject. ' +
                # When the offline index cannot answer strictly, the point-of-care summary is the
                # other retrieval surface and a session that searched only this one does not see
                # it: a session may read only this index's partial match and never open the
                # UpToDate summary that carries the recommendation.
                'the offline index did not match every term: the UpToDate point-of-care summary is '
                'a separate plugin, searched with mcp__utd__utd_search (mcp__utd__utd_read on the '
                'hit), and its summary section often states the recommendation. ' + note)
    return {'query': q, 'hits': hits, 'strict_matches': strict_n, 'broadened': broadened, 'note': note}
def _matched_headings(c: sqlite3.Connection, fq: str, doc_id: str, n: int = 6) -> list[str]:
    """The headings of a document that match the query, so get_reference can go straight there."""
    try:
        rows = c.execute(
            """SELECT s.heading FROM sections_fts JOIN sections s ON s.id = sections_fts.rowid
               WHERE sections_fts MATCH ? AND s.doc_id = ? ORDER BY bm25(sections_fts) LIMIT ?""",
            (fq, doc_id, n)).fetchall()
    except sqlite3.Error:
        return []
    return [r['heading'] for r in rows]
def title_hits(c: sqlite3.Connection, q: str, source: str, kind: str, limit: int,
               meta: dict[str, dict]) -> list[dict]:
    """Documents whose own title carries the query's subject.

    A title is the author's name for the document, so a document titled with the query's subject
    is about that subject, while a document that only mentions it in one long section is about
    something else.  The subject is the query's leading content words: sessions query
    "condition + decision" ("carpal tunnel release", "primary hyperparathyroidism fracture risk"),
    so the first two content words are the condition.  Requiring both of them in the title keeps
    the right document reachable when the decision word is absent from that document's text at
    all, which is what made "carpal tunnel release" return only anatomy chapters: the chapter
    titled "Carpal Tunnel Syndrome" does not contain the word "release".  A query of one term
    requires that term; a title that carries only one of two subject words is not a title match.
    """
    terms = [t.lower() for t in _content_terms(q)]
    if not terms:
        return []
    # A session's query is usually the condition plus the decision it is asked for ("menorrhagia
    # treatment", "progesterone functions").  The decision word is not part of the document's
    # name, so it must not be required in the title: requiring it is why a chapter titled
    # "Menorrhagia" never surfaced for "menorrhagia treatment", while a drug's short description
    # that happened to repeat both words did.  A qualifier ("most common") is not the subject
    # either: taken as one, it made every "Most common ..." table a title match for a question
    # about a named subject.  The subject is the content words with both kinds removed; the first
    # two of those name the document.
    subject = [t for t in terms if t not in DECISION_WORDS and t not in GENERIC_QUERY_WORDS][:2]
    if not subject:
        subject = [t for t in terms if t not in DECISION_WORDS][:2] or terms[:2]
    srcs = [s.strip() for s in (source or '').split(',') if s.strip()]
    where = [' AND '.join('(lower(title) LIKE ? OR lower(subtitle) LIKE ?)' for _ in subject)]
    args: list = []
    for t in subject:
        args += [f'%{t}%', f'%{t}%']
    if srcs:
        where.append('source IN (%s)' % ','.join('?' * len(srcs)))
        args.extend(srcs)
    if kind:
        where.append('kind = ?')
        args.append(kind)
    # A broad subject can be in hundreds of titles; take a wide candidate set so the specificity
    # ranking below (most of the query's terms in the title) sees the specific one, not only the
    # first titles the scan happened to reach.
    rows = c.execute(f'SELECT id, title, subtitle, source, kind, year, url FROM documents '
                     f'WHERE {" AND ".join(where)} LIMIT 200', args).fetchall()
    # The title that carries the most of the query (`Heart Failure with Reduced Ejection
    # Fraction` over `Right Heart Failure` for a query with those words) is the more specific
    # name; a guideline or policy that states a recommendation then outranks a textbook, a
    # pathway, or a phenotype or code list with the same title, and among equals the shorter
    # title is the more direct name.  A specialty guideline titled for the condition is the
    # source a session should read first for a recommendation; a textbook is for the mechanism.
    kind_rank = {'guideline': -1, 'policy': -1, 'pathway': 0, 'textbook': 0, 'topic': 1}
    def _title_key(r):
        low = (r['title'] + ' ' + (r['subtitle'] or '')).lower()
        return (-sum(1 for t in terms if t in low), kind_rank.get(r['kind'], 2),
                len(r['title']), r['title'])
    rows.sort(key=_title_key)
    out = []
    for d in rows[:max(1, min(limit, 4))]:
        # Show the section of that document where the subject occurs, not necessarily its first
        # (often a continuing-education or introduction block).
        subq = ' OR '.join('"' + t + '"' for t in subject)
        best = None
        try:
            # The section that carries the subject, not the first one: a chapter's first section
            # is often a continuing-education block that restates the title, and a PDF's first
            # page the title page.  A short front-matter section is passed over when the document
            # has a substantive one, and a section that names the decision word wins a tie.
            cands = c.execute(
                """SELECT s.heading, s.text, bm25(sections_fts) AS score
                   FROM sections_fts JOIN sections s ON s.id = sections_fts.rowid
                   WHERE sections_fts MATCH ? AND s.doc_id = ? ORDER BY score LIMIT 12""",
                (subq, d['id'])).fetchall()
            cands = [r for r in cands if not re.search(
                r'(?i)\b(continuing education|questions?|references?|bibliography|disclosure)\b', r['heading'])]
            # The section that names the decision the query asks for is the one to show: a
            # chapter's "Epidemiology" outranks its "Treatment / Management" on the bare terms
            # (the rare condition word beats the common decision word), but a session asking
            # "menorrhagia treatment" needs the treatment section.  When a section heading names
            # the decision, keep those sections and let the body score order them; otherwise the
            # subject sections stand.
            decided = [t for t in terms if t in DECISION_WORDS]
            substantive = [r for r in cands if len(r['text']) >= 400]
            if decided:
                named = [r for r in substantive
                         if any(d in r['heading'].lower() for d in decided)]
                if named:
                    substantive = named
                else:
                    cands.sort(key=lambda r: r['score']
                               - (0.4 if any(t in r['heading'].lower() for t in subject) else 0.0))
                    substantive = [r for r in cands if len(r['text']) >= 400]
            best = (substantive or cands or [None])[0]
        except sqlite3.Error:
            best = None
        if best is None:
            best = c.execute('SELECT heading, text FROM sections WHERE doc_id=? ORDER BY ordinal LIMIT 1',
                             (d['id'],)).fetchone()
        if not best:
            continue
        src = meta.get(d['source'], {})
        out.append({
            'id': d['id'], 'title': d['title'], 'subtitle': d['subtitle'] or '',
            'source': d['source'], 'source_label': src.get('label', d['source']),
            'kind': d['kind'], 'year': d['year'] or src.get('version', ''),
            'license': src.get('license', ''), 'url': d['url'] or '',
            'section': best['heading'], 'snippet': squash(best['text'])[:520], 'score': 100.0,
            'sections_matched': _matched_headings(c, subq, d['id']),
        })
    return out
def _norm_match(s: str) -> str:
    """Case- and compatibility-folded text, so a PDF ligature or a long dash still matches."""
    return unicodedata.normalize('NFKC', s or '').casefold()
def _rank_passages(rows: list, section: str) -> list:
    """Order passages whose words the filter shares: more of its words first, then nearer together.

    The full-text index ranks a long page that mentions each word once above a short passage that
    states all of them together; a filter such as "anterior ilium" then returned a muscle-energy
    chapter that never discusses the ilium.  Density and proximity are what a reader means by
    "the passage that matches", so they come before the index's own order.
    """
    terms = [w for w in re.sub(r'[^a-z0-9]+', ' ', _norm_match(section)).split() if len(w) > 2]
    if len(terms) < 2:
        return rows
    scored = []
    for i, r in enumerate(rows):
        text = re.sub(r'[^a-z0-9]+', ' ', _norm_match(r['text']))
        pos = []
        for t in terms:
            p = text.find(t)
            if p >= 0:
                pos.append(p)
        distinct = len(pos)
        span = (max(pos) - min(pos)) if len(pos) > 1 else 10 ** 9
        scored.append((distinct, -span, i, r))
    scored.sort(key=lambda x: (-x[0], -x[1], x[2]))
    return [s[3] for s in scored]
def _select_sections(c: sqlite3.Connection, doc_id: str, all_rows: list, section: str):
    """The sections a `section` hint asks for, and a note when the hint had to be reinterpreted.

    A heading is exact and cheap; a PDF guideline has only page-chunk headings, so a conceptual
    filter ("out-of-office", "management") is matched against the text as a phrase, then by the
    full-text index over the document's sections.  The caller gets the decisive passages either
    way instead of an empty answer and a list of page numbers.
    """
    if not section:
        return all_rows, ''
    def flat(v: str) -> str:
        return re.sub(r'[^a-z0-9]+', ' ', _norm_match(v)).strip()
    needle = flat(section)
    if not needle:
        return all_rows, ''
    # A heading is the section the caller named: prefer it before any section that merely
    # mentions the word.  Without this, "treatment" on a StatPearls chapter returned the
    # "Continuing Education Activity" (which contains the word) before "Treatment / Management".
    head = [r for r in all_rows if needle in flat(r['heading'])]
    if head:
        return head, ''
    words = [w for w in needle.split() if len(w) > 2]
    if words:
        head_words = [r for r in all_rows if all(w in flat(r['heading']) for w in words)]
        if head_words:
            return head_words[:6], ''
    text = [r for r in all_rows if needle in flat(r['text'])]
    if text:
        text.sort(key=lambda r: flat(r['text']).count(needle), reverse=True)
        return text[:4], (f'{section!r} is not a heading of this document; these are the sections '
                          f'that contain it')
    # A filter can name a concept the document states in other words ("electrocardiogram" for a
    # topic whose heading is "ECG", "renal dosing" for "dose adjustment in kidney impairment").
    # First the filter's own words ANDed; then, when that finds nothing, the same words ORed, so
    # a page-chunked guideline or an OCR'd book still returns its best passages instead of only a
    # list of page headings.  `rows` is initialised here: it used to be bound only inside
    # `if fq:` and an all-stop-word filter raised UnboundLocalError.
    rows = []
    fq = fts_query(section)
    if fq:
        sql = """SELECT s.heading, s.text FROM sections_fts JOIN sections s ON s.id = sections_fts.rowid
                 WHERE sections_fts MATCH ? AND s.doc_id=? ORDER BY bm25(sections_fts) LIMIT 8"""
        try:
            rows = c.execute(sql, (fq, doc_id)).fetchall()
        except sqlite3.Error:
            rows = []
        if not rows and ' AND ' in fq:
            try:
                rows = c.execute(sql, (fq.replace(' AND ', ' OR '), doc_id)).fetchall()
            except sqlite3.Error:
                rows = []
            if rows:
                return (_rank_passages(rows, section),
                        f'no heading or passage contains {section!r} verbatim; these are the '
                        f'passages that share its words, best match first')
    if rows:
        return (_rank_passages(rows, section),
                f'no heading or passage contains {section!r} verbatim; these sections match its '
                f'words and are the best passages for that filter')
    # A book indexed as one page-sized chunk per page has no heading that can match a concept.
    # Listing 60 page numbers suggests the words might be on one of them, and a session then
    # guesses pages call after call.  Say plainly that the term is absent from the document.
    page_like = sum(1 for r in all_rows
                    if re.search(r'(?:^|\| )p\. \d+', r['heading'] or ''))
    if page_like >= max(20, int(0.6 * len(all_rows))):
        first = re.search(r'(?:^|\| )p\. (\d+)', all_rows[0]['heading'] or '')
        last = re.search(r'(?:^|\| )p\. (\d+)', all_rows[-1]['heading'] or '')
        span = (f' (pp. {first.group(1)}-{last.group(1)})'
                if first and last and first.group(1) != last.group(1) else '')
        return [], (f'none of this document\'s {len(all_rows)} pages{span} contains {section!r}; '
                    f'the term is absent from this source. Read the page a search hit names, or '
                    f'use a source that covers this kind of decision')
    return [], (f'no section heading or text contains {section!r}; the document has the sections below')
_PAGE_HINT = re.compile(
    r'^\s*([a-z0-9][a-z0-9-]*)\s*:\s*(?:pp?\.?\s*)?(\d{1,5})(?:\s*[-\u2013\u2014]\s*(\d{1,5}))?\s*$',
    re.I)
_DOC_SPAN = re.compile(r':\s*(?:pp?\.?\s*)?(\d{1,5})(?:\s*[-\u2013\u2014]\s*(\d{1,5}))?$', re.I)
_SPAN_TITLE = re.compile(r'(?:pages?|pp?\.?)\s*(\d{1,5})\s*[-\u2013\u2014]\s*(\d{1,5})', re.I)
def _doc_span(doc_id: str):
    """(first page, last page) of a page-grouped document id, or None."""
    m = _DOC_SPAN.search(doc_id or '')
    if not m:
        return None
    a = int(m.group(1))
    b = int(m.group(2) or m.group(1))
    return (a, b)
def _span_of(doc_id: str, title: str = ''):
    """The page span of a page-grouped document: its title's range, else its id's.

    A Savarese group id carries only the opening page ("savarese:p061") while its title carries
    the range ("pages 61-70"); the Foundations groups carry the range in both.  Reading the id
    alone made a page-group lookup treat "p061" as the single page 61 and miss the group a
    request for page 67 must read.
    """
    m = _SPAN_TITLE.search(title or '')
    if m:
        return (int(m.group(1)), int(m.group(2)))
    return _doc_span(doc_id)
def page_group_docs(c: sqlite3.Connection, doc_id: str):
    """The page-grouped documents of a source that cover a requested page or page range.

    A session that has read "p. 1078" in a search hit often asks for it in the book's own terms
    ("foundations-omt:pp1075-1080", "savarese:p067").  Those ids are page groups, not the exact
    request, so the request is mapped onto the groups that overlap it instead of failing; the
    answer says which groups were read.
    """
    m = _PAGE_HINT.match(doc_id or '')
    if not m:
        return []
    src, a = m.group(1).lower(), int(m.group(2))
    b = int(m.group(3) or m.group(2))
    if not c.execute('SELECT 1 FROM sources WHERE id=?', (src,)).fetchone():
        return []
    rows = c.execute("SELECT id, title, source, kind, year, url FROM documents "
                     "WHERE source=? AND id LIKE ? ORDER BY id", (src, src + ':p%')).fetchall()
    if not rows:
        return []
    covers, near = [], []
    for r in rows:
        span = _span_of(r['id'], r['title'])
        if not span:
            continue
        if span[0] <= b and span[1] >= a:
            covers.append((span, r))
        else:
            distance = min(abs(span[0] - b), abs(a - span[1]))
            near.append((distance, span, r))
    if covers:
        return [r for _, r in sorted(covers, key=lambda x: x[0][0])]
    # A page just past a group's edge is usually a 1-2 page citation slip; a page far outside
    # the book is not a page group at all, and returning the index would be misleading.
    if near and min(n[0] for n in near) <= 12:
        return [r for _, _, r in sorted(near, key=lambda x: x[0])[:1]]
    return []
def _doc_slug(tail: str) -> str:
    """The last path segment of a URL-shaped id, as a document slug.

    Merck ids are URL paths ("merck:professional/<section>/<page>/<topics>"), and a session that
    read the page on merckmanuals.com types its address instead of the indexed id.  The two paths
    differ in the section and page, but end in the same document name; the site's
    "how-to-do-laparoscopy" is indexed as "laparoscopy".
    """
    seg = str(tail or '').strip().rstrip('/').rsplit('/', 1)[-1]
    seg = re.sub(r'\.(?:pdf|html?)$', '', seg, flags=re.I).lower()
    seg = re.sub(r'^(?:how-to-do|how-to|the)-', '', seg)
    seg = re.sub(r'[-_](?:procedure|procedures|technique|techniques|overview)$', '', seg)
    return re.sub(r'[^a-z0-9]+', '-', seg).strip('-')
def _tail_near(tail: str, tails: list[str], n: int = 6) -> list[str]:
    """The tails nearest to a typed tail, comparing a trailing number position by position.

    A StatPearls chapter is ``statpearls:article-17356`` and its neighbours are
    ``article-17359``, ``article-17355``, ``article-17352``, ``article-17350``.  difflib scores all
    of them, and every later id that happens to share the prefix "article-17", at the same 0.923
    (the common prefix dominates), so it offered ``article-17936`` … ``article-21756`` instead
    (a chapter id typed one digit wrong got exactly those hints).  When both tails end in a
    number, compare the numbers alone and break a tie by their numeric distance; that puts the
    one-digit-off ids first.  Other tails are compared as they are.
    """
    def digits(t: str) -> str:
        m = re.search(r'(\d{4,})$', t or '')
        return m.group(1) if m else ''

    def score(t: str) -> tuple[float, int]:
        a, b = digits(tail), digits(t)
        if a:
            if not b:
                return (0.0, 10 ** 9)
            # Compare the numbers alone, so an id of a different length (article-107236 for
            # article-17356) is not made a near match by the shared "article-1" prefix.
            r = difflib.SequenceMatcher(None, a, b).ratio()
            return (r, abs(int(a) - int(b)))
        r = difflib.SequenceMatcher(None, tail, t).ratio()
        return (r, 10 ** 9)

    ranked = sorted(((t, score(t)) for t in tails), key=lambda p: (-p[1][0], p[1][1]))
    return [t for t, s in ranked if s[0] >= 0.55][:n]
def doc_id_hints(c: sqlite3.Connection, doc_id: str, n: int = 6) -> list[str]:
    """The ids nearest to an id that does not exist, for a usable error.

    A session that mistypes the source prefix (``idse:...`` for ``idsa:...``) or the file part has
    no way to see the right id from a bare ``no document``, and a model may then repeat the same
    failing call unchanged.  Resolve the prefix through the source aliases; when it names no
    indexed source, use the closest source id and show that source's nearest documents.  This is
    only an error hint: it never changes which document is read.
    """
    raw = (doc_id or '').strip()
    m = re.match(r'^\s*([a-z0-9][a-z0-9-]*)\s*:', raw, re.I)
    if not m:
        return []
    typed = m.group(1).lower()
    known = set(sources(c))
    src = typed if typed in known else SOURCE_ALIASES.get(typed, '')
    if src not in known:
        if typed in LIVE_SOURCES:
            return []
        near_src = difflib.get_close_matches(typed, sorted(known), n=1, cutoff=0.35)
        src = near_src[0] if near_src else ''
    if not src:
        return []
    rows = c.execute('SELECT id, title FROM documents WHERE source=? ORDER BY id', (src,)).fetchall()
    if not rows:
        return []
    target = _doc_span(doc_id)
    if target:
        pick = sorted(rows, key=lambda r: abs((_span_of(r['id'], r['title']) or target)[0] - target[0]))[:n]
    else:
        # Compare the part after the prefix, so a right file id under a wrong prefix still matches.
        tail = raw.split(':', 1)[-1]
        near = _tail_near(tail, [r['id'].split(':', 1)[-1] for r in rows], n)
        pick = [r for r in rows if r['id'].split(':', 1)[-1] in near]
        if not pick:
            near_full = difflib.get_close_matches(raw, [r['id'] for r in rows], n=n, cutoff=0.3)
            pick = [r for r in rows if r['id'] in near_full] or rows[:n]
    return [r['id'] for r in pick]
_PLACEHOLDER_IDS = {'id', 'doc_id', 'docid', 'document', 'document_id', 'hit', 'hit_id', 'string',
                    'value', 'none', 'null', 'undefined', 'text', 'query', 'section'}
def _sources_named_in_text(text: str, meta: dict) -> list[str]:
    """The indexed source ids whose own words all occur in a text, longest id first.

    A session that has read ``savarese:p031`` in a hit often types the source into the tail of
    another source's id (``statpearls:article-savarese-p031``); the words after the colon name the
    source it meant, and that is a much better recovery than the nearest numeric id.
    """
    words = set(re.findall(r'[a-z][a-z0-9]*', (text or '').lower()))
    out = [sid for sid in meta if all(p in words for p in re.split(r'[-_]', sid) if p)]
    return sorted(out, key=len, reverse=True)
def _page_id_from_tail(source_id: str, tail: str) -> str:
    """The page-group document a tail names: ``...p031`` -> ``savarese:p031``."""
    m = re.search(r'(?:^|[-_\s])(pp?\.?\s*\d{1,4}(?:\s*-\s*\d{1,4})?)(?:$|[-_\s])', tail or '', re.I)
    if not m:
        return ''
    page = re.sub(r'[^0-9-]', '', m.group(1))
    if '-' in page:
        a, b = page.split('-', 1)
        return f'{source_id}:pp{int(a)}-{int(b)}'
    return f'{source_id}:p{int(page):03d}'
def _recover_doc_id(c: sqlite3.Connection, doc_id: str) -> tuple[str, str]:
    """The document a mistyped id names, and a note saying what was corrected.

    A source prefix the model typed one letter wrong (``idssa:pdf/...`` for ``idsa:pdf/...``)
    used to be a dead end even when that file existed under one indexed source; a session then
    repeated the id.  The tail after the colon is matched exactly across the sources, and a
    one-character id typo inside the right source is resolved when exactly one id is that close.
    A tail that names another indexed source and a page (``statpearls:article-savarese-p031``)
    reads that source's page group, because the session has already seen the page in a hit.
    """
    raw = str(doc_id or '').strip()
    if ':' not in raw:
        return '', ''
    src, tail = raw.split(':', 1)
    meta = sources(c)
    for cand in _sources_named_in_text(tail, meta):
        page_id = _page_id_from_tail(cand, tail)
        if page_id and c.execute('SELECT 1 FROM documents WHERE id=?', (page_id,)).fetchone():
            return page_id, (f'{raw!r} names the source {cand!r} and a page inside its tail; '
                             f'read {page_id!r} ({cand}) instead')
    if src.lower() not in meta:
        rows = c.execute("SELECT id, source FROM documents "
                         "WHERE lower(substr(id, instr(id, ':') + 1)) = lower(?) LIMIT 50",
                         (tail,)).fetchall()
        # A transposed prefix ("uspsft" for "uspstf") is a common typo and scores below difflib's
        # 0.8 although every letter is present.  Accept a close source id, and when the tail
        # exists under exactly one source accept that source's document even if the ratio is
        # modest: the tail is an exact match and only the prefix is wrong.
        close = difflib.get_close_matches(src.lower(), list(meta), n=2, cutoff=0.6)
        if len(close) == 1:
            rows = [r for r in rows if r['source'] == close[0]] or rows
        if not rows:
            near_src = difflib.get_close_matches(src.lower(), list(meta), n=2, cutoff=0.5)
            if len(near_src) == 1:
                rows = c.execute("SELECT id, source FROM documents WHERE source=? "
                                 "AND lower(substr(id, instr(id, ':') + 1)) = lower(?) LIMIT 2",
                                 (near_src[0], tail)).fetchall()
        if len(rows) == 1:
            return rows[0]['id'], (f"{src!r} is not an indexed source id; read {rows[0]['id']} "
                                   f"({rows[0]['source']}) instead")
        if len({r['source'] for r in rows}) == 1:
            ratio = difflib.SequenceMatcher(None, src.lower(), rows[0]['source']).ratio()
            if ratio >= 0.5:
                return rows[0]['id'], (f"{src!r} is not an indexed source id; read {rows[0]['id']} "
                                       f"({rows[0]['source']}) instead")
        return '', ''
    # A URL path typed as the id: the source's own page address ends in the document slug even
    # when the section and page paths differ from the index's.  Compare the slug with the
    # source's own document slugs; a unique match is the document the session was reading.
    if '/' in tail:
        typed_slug = _doc_slug(tail)
        if len(typed_slug) >= 4:
            rows = [r[0] for r in c.execute('SELECT id FROM documents WHERE source=?',
                                            (src.lower(),)).fetchall()]
            slugs = {_doc_slug(r.split(':', 1)[-1]): r for r in rows}
            if typed_slug in slugs:
                hit = slugs[typed_slug]
                return hit, (f'{raw!r} is a page path, not an indexed id; read {hit!r}, the '
                             f'indexed document with the same slug')
            near_slug = difflib.get_close_matches(typed_slug, list(slugs), n=2, cutoff=0.88)
            if len(near_slug) == 1:
                hit = slugs[near_slug[0]]
                return hit, (f'{raw!r} is a page path, not an indexed id; read {hit!r}, the '
                             f'indexed document with the nearest slug')
    # A chapter id typed with the right chapter number and a guessed title
    # ("goodman:28-Drugs-of-Abuse" for "goodman:28-Drug-Use-Disorders-and-Addiction") names a
    # chapter that exists.  When exactly one indexed document of that source begins with that
    # chapter number, read it and say what was read; the nearest-title hints alone can send a
    # session to several unrelated chapters.
    chap = re.match(r'^\s*(\d{1,3})\s*[-_.]', tail)
    if chap:
        n = int(chap.group(1))
        rows = c.execute('SELECT id FROM documents WHERE source=? AND id LIKE ?',
                         (src.lower(), src.lower() + ':' + str(n) + '%')).fetchall()
        hits = [r['id'] for r in rows
                if re.match('^' + re.escape(src.lower()) + ':' + str(n) + '-', r['id'], re.I)]
        if len(hits) == 1:
            return hits[0], (f'{raw!r} names chapter {n} of {src}; read {hits[0]!r}, the indexed '
                             f'document for that chapter')
    # A chapter number typed against a source whose ids are the publisher's section ids rather
    # than "chapter-N" ("adams:33"): the chapter number is in the document's subtitle, so read
    # the one indexed chapter of that source with that number instead of the nearest ids.
    chap = re.match(r'^\s*(?:chapter\s*[-_.]?\s*)?(\d{1,3})(?:[-_.]|\s|$)', tail, re.I)
    if chap:
        n = int(chap.group(1))

        def _chapter_no(subtitle: str) -> int:
            m = re.search(r'chapter\s+(\d+)\s*$', subtitle or '', re.I)
            return int(m.group(1)) if m else 0

        rows = [r for r in c.execute(
            'SELECT id, subtitle FROM documents WHERE source=? AND lower(subtitle) LIKE ?',
            (src.lower(), '%chapter %')).fetchall() if _chapter_no(r['subtitle']) == n]
        if len(rows) == 1:
            return rows[0]['id'], (f'{raw!r} names chapter {n} of {src}; read {rows[0]["id"]!r}, '
                                   f'the indexed document for that chapter')
    # A document title typed as the id ("braunwald:cardiovascular-disease-past-present-and-future"):
    # the tail's words are the document's own title, not an id, and the nearest-id hints send the
    # session to publisher PIIs it cannot read.  Read the one document of that source whose title
    # carries all (or all but one) of the tail's words and say what was read.
    if '/' not in tail and not re.search(r'\d', tail or ''):
        words = [w for w in re.split(r'[^a-z0-9]+', tail.lower()) if len(w) > 2]
        if len(words) >= 3:
            rows = c.execute('SELECT id, title FROM documents WHERE source=? LIMIT 8000',
                             (src.lower(),)).fetchall()

            def _title_words(r: sqlite3.Row) -> int:
                t = {w for w in re.split(r'[^a-z0-9]+', (r['title'] or '').lower()) if len(w) > 2}
                return sum(1 for w in words if w in t)

            scored = sorted(((_title_words(r), r) for r in rows), key=lambda x: -x[0])
            if scored and scored[0][0] >= len(words) - 1 and scored[0][0] >= 3:
                if len(scored) == 1 or scored[1][0] < scored[0][0]:
                    best = scored[0][1]
                    return best['id'], (f'{raw!r} is a title, not an indexed id; read '
                                        f'{best["id"]!r} ({best["title"]})')
    within = [r[0] for r in c.execute('SELECT id FROM documents WHERE source=? LIMIT 8000', (src.lower(),))]
    near = difflib.get_close_matches(raw, within, n=3, cutoff=0.9)
    if len(near) == 1:
        return near[0], f'{raw!r} is not an exact id; read the nearest indexed id {near[0]!r}'
    if len(near) > 1:
        # A single extra or missing character inside a long numeric id (a publisher's PII, an
        # article number) is a clear typo even when difflib offers several candidates: the best
        # is far closer than the next.  Robbins ids carry a long numeric PII, and a session that
        # adds one zero to it would otherwise get the same "no document" error on every retry.
        first = difflib.SequenceMatcher(None, raw, near[0]).ratio()
        second = difflib.SequenceMatcher(None, raw, near[1]).ratio()
        if first >= 0.97 and first - second >= 0.02:
            return near[0], f'{raw!r} is not an exact id; read the nearest indexed id {near[0]!r}'
    return '', ''
def _passage_window(text: str, section: str, budget: int) -> tuple[str, bool]:
    """The part of a long section around the filter's first match, and whether it was shifted.

    A section can be a whole published table (the CDC MEC appendices are one section of tens of
    thousands of characters).  A filter that matches text rather than a heading used to return
    that section from its first character, so the matched row sat past `max_chars` and the
    session read the table's introduction instead of the row it asked for.  A window centred on
    the match is what the caller meant.
    """
    if len(text) <= budget:
        return text, False
    hay = _norm_match(text)
    needle = re.sub(r'\s+', ' ', _norm_match(section)).strip()
    pos = -1
    if len(needle) > 3:
        pos = hay.find(needle)
    if pos < 0:
        terms = [t for t in re.split(r'[^a-z0-9]+', needle) if len(t) > 2]
        for t in sorted(terms, key=len, reverse=True):
            p = hay.find(t)
            if p >= 0 and (pos < 0 or p < pos):
                pos = p
    if pos < 0:
        return text[:budget], False
    pos = min(pos, len(text) - 1)
    start = max(0, pos - 700)
    end = min(len(text), start + budget)
    if end - start < budget:
        start = max(0, end - budget)
    return text[start:end], start > 0
def get_doc(c: sqlite3.Connection, doc_id: str, section: str = '', max_chars: int = 60000) -> dict:
    # The schema's own parameter name ("id") is not a document id; a model that copies it would
    # otherwise repeat the same failing call.  Say what to pass instead of "no document `id`".
    if str(doc_id or '').strip().strip('`"\'').lower() in _PLACEHOLDER_IDS:
        raise ValueError('the `id` argument must be a document id returned by search_medical_references '
                         '(for example idsa:pdf/... or statpearls:article-12345), not the parameter name. '
                         'Search first, then pass the id printed under a hit.')
    if len(str(doc_id or '')) > 240:
        raise ValueError('the `id` argument looks like a phrase, not a document id: pass the id line '
                         'printed under a search hit, or a PMID / NBK chapter id')
    d = c.execute('SELECT * FROM documents WHERE id=?', (doc_id,)).fetchone()
    recovered, recovered_note = '', ''
    if not d:
        # An ICD-10-CM code with a subcode (icd10:M171, icd10:M17.1) is a section of its
        # three-character category document, not a document id of its own.  Read that section
        # instead of answering "no document": otherwise a session that types icd10:M15,
        # icd10:M16, ... gets a list of unrelated codes for each while the category document it
        # wants is in the index.
        m = re.fullmatch(r'\s*icd10\s*:\s*([A-Za-z][A-Za-z0-9][A-Za-z0-9])(?:\.?([A-Za-z0-9]{1,4}))?\s*',
                         str(doc_id or ''), re.I)
        if m:
            cat = m.group(1).upper()
            sub = (m.group(2) or '').upper()
            cat_id = 'icd10:' + cat
            if c.execute('SELECT 1 FROM documents WHERE id=?', (cat_id,)).fetchone():
                if sub:
                    code = cat + '.' + sub
                    if not section:
                        section = code
                    if c.execute('SELECT 1 FROM sections WHERE doc_id=? AND heading LIKE ? LIMIT 1',
                                 (cat_id, '%| ' + code + ' %')).fetchone():
                        recovered_note = (f'{doc_id!r} is an ICD-10-CM code; read its section of the '
                                          f'category document {cat_id!r}')
                    else:
                        # The category exists but the code does not: the FY2027 release has
                        # dropped it or the code is mistyped.  Return the category's codes and
                        # say plainly that the code is not among them, so a "successful" read
                        # of unrelated codes is not mistaken for the code's own text.
                        recovered_note = (f'{doc_id!r} is not a code in category {cat_id!r} in '
                                          f'this FY2027 release; the codes of the category are '
                                          f'below. Check the code and its specificity.')
                doc_id = cat_id
                d = c.execute('SELECT * FROM documents WHERE id=?', (doc_id,)).fetchone()
    if not d:
        recovered, recovered_note = _recover_doc_id(c, doc_id)
        if recovered:
            doc_id = recovered
            d = c.execute('SELECT * FROM documents WHERE id=?', (doc_id,)).fetchone()
    if not d and re.search(r':\s*(?:pp?\.?\s*)?\d', doc_id or '', re.I):
        groups = page_group_docs(c, doc_id)
        if groups:
            base = None
            out, total = [], 0
            for g in groups:
                doc = get_doc(c, g['id'], section, max_chars - total)
                if base is None:
                    base = {k: v for k, v in doc.items() if k not in ('sections', 'returned_chars')}
                for sec in doc.get('sections') or []:
                    if total + len(sec['text']) > max(1000, int(max_chars or 60000)):
                        break
                    out.append({'heading': f"{g['id']} | {sec['heading']}", 'text': sec['text']})
                    total += len(sec['text'])
                if total >= max(1000, int(max_chars or 60000)):
                    break
            if base is not None:
                base['sections'] = out
                base['returned_chars'] = total
                base['note'] = (f"{doc_id} is a page reference, not a document id; read from the page "
                                f"group(s) {', '.join(g['id'] for g in groups)} that cover it")
                return base
    if not d:
        # A visible search hit prints a long id; a session that copies only its first part gets
        # `aha:2021` (the year) instead of the 2021 stroke-guideline id, and a bare error costs
        # a step and hides the documents the hit list already showed it.  When the id is a
        # source and a four-digit year, answer with that source's documents of that year and
        # their ids.
        m = re.fullmatch(r'\s*([a-z0-9][a-z0-9-]*)\s*:\s*((?:19|20)\d{2})\s*', str(doc_id or ''), re.I)
        if m:
            src_meta = sources(c)
            src_id = m.group(1).lower()
            if src_id not in src_meta and SOURCE_ALIASES.get(src_id) in src_meta:
                src_id = SOURCE_ALIASES[src_id]
            if src_id in src_meta:
                year = m.group(2)
                rows = c.execute('SELECT id, title FROM documents WHERE source=? AND year=? '
                                 'ORDER BY title', (src_id, year)).fetchall()
                if rows:
                    sm = src_meta[src_id]
                    return {'id': doc_id, 'title': f'{sm.get("label", src_id)} — documents from {year}',
                            'subtitle': f'{len(rows)} document(s)', 'source': src_id,
                            'source_label': sm.get('label', src_id), 'kind': 'document list',
                            'year': year, 'license': sm.get('license', ''), 'url': sm.get('url', ''),
                            'updated': '', 'authors': [], 'sections_total': 0, 'sections': [],
                            'matches': [{'id': r['id'], 'title': r['title']} for r in rows[:60]],
                            'note': (f'`{doc_id}` is a source and a year, not a document id. These '
                                     f'are the {len(rows)} indexed {src_id} document(s) dated {year}; '
                                     f'call get_reference again with one of their ids and a section.')}
        external = get_external(doc_id, section, max_chars) if 'get_external' in globals() else None
        if external is not None:
            return external
        hints = doc_id_hints(c, doc_id)
        typed = (re.match(r'^\s*([a-z0-9][a-z0-9-]*)\s*:', doc_id or '', re.I) or [None, ''])[1].lower()
        hint = (f'; ids of that source near it: {", ".join(hints)}' if hints else '')
        if hints and typed and typed not in sources(c):
            hint = f' (`{typed}` is not an indexed source id{hint})'
        raise ValueError(f'no document `{doc_id}`; search first and use a hit id{hint}, '
                         f'or pass a PubMed PMID / NBK book-chapter id')
    src = sources(c).get(d['source'], {})
    try:
        extra = json.loads(d['extra'] or '{}')
    except ValueError:
        extra = {}
    all_rows = c.execute('SELECT heading, text FROM sections WHERE doc_id=? ORDER BY ordinal', (doc_id,)).fetchall()
    rows, note = _select_sections(c, doc_id, all_rows, section)
    if recovered_note:
        note = (recovered_note + ('; ' + note if note else ''))
    base = {'id': d['id'], 'title': d['title'], 'subtitle': d['subtitle'] or '',
            'source': d['source'], 'source_label': src.get('label', d['source']),
            'kind': d['kind'], 'year': d['year'] or src.get('version', ''),
            'license': extra.get('licence_url') or src.get('license', ''), 'url': d['url'] or '',
            'updated': extra.get('updated', ''), 'authors': extra.get('authors', []),
            'sections_total': len(all_rows)}
    if section and not rows:
        headings = [r['heading'] for r in all_rows]
        return {**base, 'returned_chars': 0, 'sections': [],
                'headings': headings[:60], 'headings_total': len(headings), 'note': note}
    max_chars = max(1000, min(int(max_chars or 60000), 200000))
    # A filter that matched a section's text (not its heading) may sit deep inside a long table
    # or page group; show the passage around the match rather than the start of the section.
    windowed = bool(section) and bool(note) and (
        'contain' in note or 'match its words' in note or 'share its words' in note)
    budget = max(1200, max_chars // max(1, len(rows))) if windowed else max_chars
    out, total, shifted = [], 0, False
    for r in rows:
        t = r['text']
        if windowed:
            t, moved = _passage_window(t, section, min(budget, max_chars - total))
            shifted = shifted or moved
            if moved:
                t = '\u2026 ' + t
        if total + len(t) > max_chars:
            t = t[:max(0, max_chars - total)]
        if not t:
            break
        out.append({'heading': r['heading'], 'text': t})
        total += len(t)
        if total >= max_chars:
            break
    if shifted:
        note = (note + '; the passage shown begins at the first match of the filter inside the '
                        'section') if note else ('the passage shown begins at the first match of '
                                                'the filter inside the section')
    return {**base, 'returned_chars': total, 'sections': out,
            'note': note or 'the text is the indexed source, not a summary'}
def norm_name(s: str) -> str:
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()
def _open(url: str, timeout: int, attempts: int = 3) -> bytes:
    """Open a URL, retrying a throttled or transiently failing server a few times."""
    req = urllib.request.Request(url, headers={'User-Agent': 'medref/1.0 (medical reference service)'})
    last = None
    for attempt in range(max(1, attempts)):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, ConnectionError) as e:
            last = e
        if attempt < attempts - 1:
            time.sleep(1.0 + attempt)
    raise last  # type: ignore[misc]
def http_json(url: str, timeout: int = 25) -> dict:
    return json.loads(_open(url, timeout).decode('utf-8', 'replace'))
def http_text(url: str, timeout: int = 30, attempts: int = 3) -> str:
    return _open(url, timeout, attempts).decode('utf-8', 'replace')
def _txt_el(el) -> str:
    """All text of an element, whitespace-normalised."""
    return ' '.join(''.join(el.itertext()).split()) if el is not None else ''
def _jats_article(xml: str):
    """The <article> element of a JATS full-text document, or None."""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return None
    return root.find('.//article')
def _jats_paragraphs(art):
    """The body paragraphs of a JATS article in reading order, with their section path.

    Returns None when the document has no body: the publisher did not deposit the full text
    (NCBI serves only the abstract) or the XML is a metadata record.
    """
    body = art.find('body')
    if body is None:
        return None
    paras: list[tuple[str, str]] = []

    def walk(el, section):
        for ch in el:
            if ch.tag == 'sec':
                st = _txt_el(ch.find('title'))
                walk(ch, (section + ' | ' + st) if section and st else (st or section))
            elif ch.tag == 'p':
                txt = _txt_el(ch)
                if len(txt) >= 80:
                    paras.append((section, txt))

    walk(body, '')
    return paras
def _jats_license(art) -> str:
    el = art.find('.//permissions/license')
    return _txt_el(el)[:300] if el is not None else ''
def _jats_select(art, terms: list[str], url: str, origin: str,
                 max_passages: int = 3, max_chars: int = 1200) -> dict | None:
    """The matching paragraphs, or the opening paragraphs when the filter matches none.

    A session asks for the passage that carries a word; when the article never uses that word
    (a synonym, a different notation) an empty answer is indistinguishable from "the article is
    not readable".  The opening paragraphs are what a reader would read first and they say what
    the article is about, so they are returned with matched=False and a note instead of nothing.
    """
    if art is None:
        return None
    paras = _jats_paragraphs(art)
    if paras is None:
        return {'passages': [], 'matched': False, 'has_body': False, 'url': url,
                'origin': origin, 'license': _jats_license(art)}
    need = min(2, len(terms)) if terms else 0
    scored = []
    for section, txt in paras:
        low = txt.lower()
        distinct = sum(1 for t in terms if t in low)
        if terms and distinct < max(1, need):
            continue
        score = sum(low.count(t) for t in terms) + 3 * distinct
        scored.append((score, distinct, section, txt))
    matched = bool(scored and terms)
    if not scored:
        scored = [(0, 0, sec, txt) for sec, txt in paras[:max_passages]]
    scored.sort(key=lambda x: (-x[0], -x[1]))
    passages = [{'section': sec.split(' | ')[-1] if sec else 'Body', 'text': txt[:max_chars]}
                for _score, _d, sec, txt in scored[:max_passages]]
    return {'passages': passages, 'matched': matched, 'has_body': True, 'url': url,
            'origin': origin, 'license': _jats_license(art)}

# ------------------------------------------------------------------ HTTP
# Path -> handler(connection, body), filled by the installed plugins.
ROUTE_HANDLERS: dict = {}


def dispatch(path: str, body: dict) -> dict:
    c = db()
    try:
        handler = ROUTE_HANDLERS.get(path)
        if handler is None:
            raise ValueError(f'unknown endpoint {path}')
        return handler(c, body)
    finally:
        c.close()


class Handler(BaseHTTPRequestHandler):
    server_version = 'medref/1.0'

    def _send(self, code: int, obj: dict) -> None:
        data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path.split('?')[0] in ('/health', '/'):
            try:
                c = db()
                n = c.execute('SELECT count(*) FROM documents').fetchone()[0]
                s = c.execute('SELECT count(*) FROM sections').fetchone()[0]
                src = [r['id'] for r in c.execute('SELECT id FROM sources ORDER BY id')]
                c.close()
                self._send(200, {'ok': True, 'documents': n, 'sections': s, 'sources': src, 'db': DB})
            except Exception as e:  # noqa: BLE001
                self._send(500, {'ok': False, 'error': str(e)})
            return
        self._send(404, {'error': 'not found'})

    def do_POST(self) -> None:
        path = self.path.split('?')[0]
        try:
            n = int(self.headers.get('Content-Length') or 0)
            raw = self.rfile.read(n) if n else b'{}'
            body = json.loads(raw.decode('utf-8') or '{}')
            if not isinstance(body, dict):
                raise ValueError('the body is a JSON object')
            with SLOTS:
                self._send(200, dispatch(path, body))
        except (ValueError, KeyError, TypeError) as e:
            self._send(400, {'error': str(e)})
        except Exception as e:  # noqa: BLE001
            self._send(500, {'error': f'{type(e).__name__}: {e}'})

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write('%s %s\n' % (self.log_date_time_string(), fmt % args))


def main() -> None:
    if not Path(DB).exists():
        raise SystemExit(f'index not found: {DB}')
    srv = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    srv.daemon_threads = True
    srv.request_queue_size = 128
    print(f'medref_api listening on :{PORT}, index {DB}', flush=True)
    srv.serve_forever()
