# medical_calculator: the published formulas and, for a score not among them, the MDCalc criteria.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

import formulas  # noqa: E402  (medical-calculator/formulas/)

_SUPERSCRIPT_DIGITS = str.maketrans({
    '⁰': '0', '¹': '1', '²': '2', '³': '3', '⁴': '4',
    '⁵': '5', '⁶': '6', '⁷': '7', '⁸': '8', '⁹': '9',
    '₀': '0', '₁': '1', '₂': '2', '₃': '3', '₄': '4',
    '₅': '5', '₆': '6', '₇': '7', '₈': '8', '₉': '9',
})

def _fold_superscripts(s: str) -> str:
    """Fold Unicode superscript/subscript digits to plain digits (ABCD² -> ABCD2).

    A score's publisher writes its version with a superscript (ABCD², CHA₂DS₂-VASc).  The
    FTS tokenizer and a LIKE match on the title do not see the digit, so a session that types
    the score's plain name gets no match while the page is in the index under its slug.
    """
    return (s or '').translate(_SUPERSCRIPT_DIGITS)

def mdcalc_lookup(c: sqlite3.Connection, name: str, max_chars: int = 7000) -> dict:
    """The published criteria of a score the formula library does not compute.

    The library computes 42 formulas; MDCalc publishes 882 scores and classification criteria.
    A session that calls medical_calculator with a name outside the library wants the criteria,
    not an error: this searches the MDCalc documents by the name and returns the matching
    calculator's formula/criteria, its input points and its interpretation, with its URL.
    """
    name = (name or '').strip()
    if not name:
        raise ValueError('give a formula id or a score name; call medical_calculator with no formula to list '
                         'the computed formulas')
    # The words that name a score are its distinctive words; "score", "criteria" and "risk" are
    # in half the titles and must not turn a nonsense name into a hit.
    generic = {'score', 'scores', 'criteria', 'criterion', 'classification', 'calculator', 'risk',
               'index', 'rule', 'scale', 'model', 'staging', 'grade', 'class', 'for', 'and', 'the'}
    words = [w for w in re.findall(r'[a-z0-9]+', name.lower()) if len(w) > 2 and w not in generic]

    def plausible(title: str) -> bool:
        toks = set(re.findall(r'[a-z0-9]+', (title or '').lower()))
        # A score name often carries its version as a suffix ("NEWS2", "qSOFA2"): compare the
        # word without its digits too, so "news2" matches the page's "NEWS 2" and "NEWS".
        toks |= {t.rstrip('0123456789') for t in toks}
        return any(w in toks or w.rstrip('0123456789') in toks for w in words) if words else False

    hits, body_hits = [], []
    try:
        raw = search(c, name, 'mdcalc', '', 5).get('hits') or []
        hits = [h for h in raw if plausible(h.get('title', ''))]
        # A score's name is often not in the page's title: MDCalc files the Rumack-Matthew
        # nomogram under "Acetaminophen Overdose and NAC Dosing", so a title test discarded the
        # page whose own text carries the name and medical_calculator answered a real score with
        # "unknown formula".  The body hit must carry the name's own distinctive words: the FTS
        # may have matched only a generic word ("score"), which would turn a nonsense name into
        # the first calculator page.
        def has_words(doc_id) -> bool:
            text = ' '.join((r['text'] or '') for r in c.execute(
                'SELECT text FROM sections WHERE doc_id=?', (doc_id,))).lower()
            return sum(1 for w in words if w in text) >= min(2, len(words))

        body_hits = [h for h in raw
                     if not plausible(h.get('title', '')) and has_words(h['id'])]
    except (ValueError, sqlite3.Error):
        hits, body_hits = [], []
    if not hits:
        folded = _fold_superscripts(name).lower()
        like = '%' + re.sub(r'[^a-z0-9]+', '%', folded).strip('%') + '%'
        rows = c.execute("SELECT id, title, url FROM documents WHERE source='mdcalc' AND "
                         "lower(title) LIKE ? LIMIT 8", (like,)).fetchall()
        hits = [{'id': r[0], 'title': r[1], 'url': r[2]} for r in rows if plausible(r[1])]
    if not hits and body_hits:
        hits = body_hits
    if not hits:
        # The title's superscript digit is invisible to the index and to a LIKE on the title
        # (ABCD² does not match 'abcd2'), but the document id is the publisher's slug and
        # carries the plain digit.  Match the score's name against the slug too.
        slug = re.sub(r'[^a-z0-9]+', '', _fold_superscripts(name).lower())
        # Use the name's most distinctive word, so a generic word ('risk') does not turn a
        # nonsense call into the first document whose id happens to contain it.
        key_word = re.sub(r'[^a-z0-9]+', '',
                          _fold_superscripts(max(words, key=len)).lower()) if words else ''
        if len(slug) >= 3 and key_word:
            rows = c.execute("SELECT id, title, url FROM documents WHERE source='mdcalc'").fetchall()
            hits = [{'id': r[0], 'title': r[1], 'url': r[2]} for r in rows
                    if key_word in re.sub(r'[^a-z0-9]+', '', _fold_superscripts(r[0]).lower())]
    if not hits:
        # Some published scores (NEWS2, Beers, STOPP/START, Sepsis-3) are in the criteria library
        # rather than in MDCalc: read the criterion's own points and thresholds instead of
        # answering a named score with an error.
        try:
            hits = [h for h in (search(c, name, 'criteria', '', 4).get('hits') or [])
                    if plausible(h.get('title', ''))]
        except (ValueError, sqlite3.Error):
            hits = []
        if hits:
            docs = []
            for h in hits[:2]:
                secs = c.execute('SELECT heading, text FROM sections WHERE doc_id=? ORDER BY ordinal',
                                 (h['id'],)).fetchall()
                chosen, total, text = [], 0, []
                for r in secs:
                    t = r['text']
                    if total + len(t) > max_chars:
                        t = t[:max(0, max_chars - total)]
                    if not t:
                        break
                    text.append({'heading': r['heading'], 'text': t})
                    total += len(t)
                    if total >= max_chars:
                        break
                docs.append({'id': h['id'], 'title': h.get('title', ''), 'url': h.get('url', ''),
                             'sections': text})
            return {'formula': name, 'not_computed': True, 'criteria': docs,
                    'note': (f'"{name}" is not one of the formulas this library computes. The '
                             'published clinical criterion is below: read its own points and '
                             'thresholds and apply them to the case. It comes from the indexed '
                             'criteria and definitions library; check its date with the clinical '
                             'picture.')}
        raise ValueError(f'unknown formula `{name}`; the computed library is listed by medical_calculator '
                         f'with no formula, and no MDCalc score or indexed clinical criterion matches '
                         f'that name either')
    docs = []
    for h in hits[:2]:
        secs = c.execute('SELECT heading, text FROM sections WHERE doc_id=? ORDER BY ordinal',
                         (h['id'],)).fetchall()
        chosen = [r for r in secs if any(k in r['heading'] for k in
                                         ('Formula / Criteria', 'Inputs and points', 'Interpretation',
                                          'When to use'))]
        if not chosen:
            chosen = secs[:2]
        text, total = [], 0
        for r in chosen:
            t = r['text']
            if total + len(t) > max_chars:
                t = t[:max(0, max_chars - total)]
            if not t:
                break
            text.append({'heading': r['heading'], 'text': t})
            total += len(t)
            if total >= max_chars:
                break
        docs.append({'id': h['id'], 'title': h.get('title', ''), 'url': h.get('url', ''),
                     'sections': text})
    return {'formula': name, 'not_computed': True, 'mdcalc': docs,
            'note': (f'"{name}" is not one of the formulas this library computes. The published criteria are '
                     'below: the points are summed by hand, and the thresholds are in the interpretation. '
                     'The text is MDCalc; check its date with the clinical picture.')}


def _route_calculate(c, body):
    try:
        return formulas.compute(body.get('formula', ''), body.get('inputs') or {})
    except ValueError as e:
        # A name outside the computed library is a request for the published score, not a
        # broken call: answer with the MDCalc criteria instead of an error.
        if 'unknown formula' not in str(e):
            raise
        return mdcalc_lookup(c, body.get('formula', ''))


def _route_catalogue(c, body):
    return {'formulas': formulas.catalogue()}


ROUTE_HANDLERS['/calculate'] = _route_calculate
ROUTE_HANDLERS['/catalogue'] = _route_catalogue
