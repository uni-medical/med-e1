# The AACOM Glossary of Osteopathic Terminology: entries read from the glossary PDF.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

# ------------------------------------------------------------------ osteopathic terminology
# The AACOM Glossary of Osteopathic Terminology is the nomenclature standard the osteopathic
# items turn on (sacral torsion, Fryette type I/II, cranial strain patterns, muscle energy,
# counterstrain, ...).  It is not in the main index: the glossary is a separate, copyrighted
# reference, so it is read at run time from a local copy (`aacom-osteopathic-glossary` under
# MEDREF_RAW, mounted read-only) and parsed once in memory; nothing is written into the
# plugin.  The glossary PDF is AES-encrypted, so the image carries `cryptography` for pypdf.
# When the local copy is not mounted, the service falls back to the Internet Archive capture of
# the published third edition (AACOM, 2017).
try:  # pypdf is installed in the service image; the endpoint says so when it is absent
    from pypdf import PdfReader  # type: ignore
except Exception:  # noqa: BLE001
    PdfReader = None

OMT_RESOURCE = 'aacom-osteopathic-glossary'

OMT_URLS = (
    'https://web.archive.org/web/2020id_/https://www.aacom.org/docs/default-source/publications/glossary2017.pdf',
    'https://web.archive.org/web/2023/https://www.aacom.org/docs/default-source/publications/glossary2017.pdf',
)

OMT_SOURCE = {
    'title': 'Glossary of Osteopathic Terminology, Third Edition',
    'publisher': 'American Association of Colleges of Osteopathic Medicine (AACOM)',
    'year': '2017',
    'url': 'https://www.aacom.org/docs/default-source/publications/glossary2017.pdf',
    'license': 'Copyright © 2017 AACOM; posted publicly for osteopathic medical education. '
               'Confirm reuse terms with AACOM; this service reads the published glossary and does not redistribute it.',
}

_omt_lock = threading.Lock()

_omt_cache: list[dict] | None = None

_omt_origin = ''

def _omt_pdf_bytes() -> bytes:
    """The glossary PDF from the local copy (MEDREF_RAW), or from the open AACOM copy."""
    roots = [RAW / OMT_RESOURCE]
    roots += list(RAW.glob(OMT_RESOURCE + '/get_*/files'))
    for root in roots:
        try:
            files = [p for p in root.rglob('*') if p.is_file() and p.suffix.lower() == '.pdf']
        except OSError:
            files = []
        if files:
            files.sort(key=lambda p: (0 if 'gloss' in p.name.lower() else 1, len(p.name)))
            return files[0].read_bytes()
    last = None
    for url in OMT_URLS:
        try:
            return _open(url, timeout=30, attempts=1)
        except Exception as e:  # noqa: BLE001  (try the next capture)
            last = e
    raise ValueError('the AACOM glossary could not be read from the local copy or the open archive; '
                     f'the osteopathic terminology lookup is unavailable ({type(last).__name__ if last else "no source"})')

_OMT_TERM_MARK = '\x01'  # first run set in the glossary's bold term face

def _omt_join(runs: list[str]) -> str:
    """One line's runs joined as the page sets them: no space before punctuation."""
    out = ''
    for t in runs:
        t = t.strip()
        if not t:
            continue
        if not out:
            out = t
        elif t[:1] in '.,;:!?)]}%' or out.endswith(('(', '[', '{', '/', '\u2013', '\u2212')):
            out += t
        else:
            out += ' ' + t
    return out

def _omt_page_text(page) -> str:
    """One glossary column-page in reading order: left column, then right column.

    The PDF is set in two columns; a plain text extraction interleaves them.  The coordinate
    visitor gives each run's x/y and its face, so runs are grouped into the two columns and then
    into lines inside each column.  The glossary sets every term in its bold condensed face; a
    line whose first run is that face is marked with `_OMT_TERM_MARK`, so a lowercase term that
    starts a new entry in the middle of a column is still recognised (the words alone do not tell
    a term from a body line, and a definition bled into the next entry otherwise).
    """
    parts = []

    def visitor(text, cm, tm, font_dict, font_size):
        t = ' '.join((text or '').split())
        if t:
            face = str((font_dict or {}).get('/BaseFont', '')).lower()
            # The glossary sets its terms in UniversLTStd-BoldCn; other bold faces set section
            # headers (MyriadPro-Bold) and running heads, which are not terms.
            bold = 'boldcn' in face
            parts.append((tm[4], tm[5], t, bold))

    page.extract_text(visitor_text=visitor)
    w, h = float(page.mediabox.width), float(page.mediabox.height)
    parts = [p for p in parts if 30 < p[1] < h - 25]
    two = sum(1 for x, _y, _t, _b in parts if x > w * 0.45) > max(4, len(parts) * 0.06)
    columns = [[], []]
    for x, y, t, b in parts:
        columns[1 if two and x >= w * 0.45 else 0].append((x, y, t, b))
    out = []
    for ci, col in enumerate(columns):
        rows: dict = {}
        for x, y, t, b in col:
            rows.setdefault(round(y * 2) / 2, []).append((x, t, b))
        lines = []
        for y in sorted(rows, reverse=True):
            runs = sorted(rows[y])
            line = _omt_join([t for _x, t, _b in runs])
            # a term line: the first run is the bold term face, or the line opens with a dash run
            # followed by the bold face (`–` set separately from the term in the PDF)
            mark = bool(runs) and (runs[0][2] or
                                   (len(runs) > 1 and runs[1][2]
                                    and not runs[0][1].strip('\u2013\u2212- ')))
            lines.append((_OMT_TERM_MARK + line) if mark else line)
        if ci:
            out.append('\f')  # a column boundary
        out.extend(lines)
    return '\n'.join(out)

_OMT_ENTRY_LINE = re.compile(r"^(?:[–−-]\s*)?([A-Za-z][^.]{0,120})\.\s")

_OMT_BAD_TERM_START = set('''findings also see note the a an in this these there when if for with two one three four
    from by as it its their on at to of and or but however most some all each other such where which
    what who how not no yes figure table'''.split())

def _omt_blocks(pages: list[tuple[int, str]]) -> list[dict]:
    """Term blocks: a line that starts a term opens a block, its following lines are the body.

    A line marked `_OMT_TERM_MARK` is set in the glossary's term face.  It starts a term when it
    carries the term's full stop, or when the next line carries the same mark (the term wraps
    inside the column).  A bold line without either is a subheading inside the entry, not a term.
    The old line-shape test is kept as the fallback for a page whose extraction carries no faces.
    """
    blocks: list[dict] = []
    current = None
    open_term = False
    column_start = True
    marked_seen = False

    def next_marked(lines: list[str], i: int) -> bool:
        for j in range(i + 1, min(i + 4, len(lines))):
            nxt = lines[j].strip()
            if not nxt or nxt == '\f':
                continue
            return nxt.startswith(_OMT_TERM_MARK)
        return False

    for page_no, text in pages:
        column_start = True
        lines = text.split('\n')
        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue
            if line == '\f':
                column_start = True
                continue
            marked = line.startswith(_OMT_TERM_MARK)
            if marked:
                line = line[1:].strip()
                marked_seen = True
            if not line:
                continue
            if current is not None and open_term:
                # the term itself wrapped inside the column; this line continues it
                current['text'] += ' ' + line
                term_part = line.split('.')[0].strip()
                if term_part:
                    current['term'] = (current['term'] + ' ' + term_part).strip()[:120]
                open_term = '.' not in line
                continue
            is_entry = False
            term = ''
            if marked:
                if '.' in line or next_marked(lines, i):
                    is_entry = True
                    term = line.lstrip('–−- ').split('.')[0]
            elif not marked_seen:
                if line.startswith(('–', '−', '-')):
                    is_entry = True
                    term = line.lstrip('–−- ').split('.')[0]
                else:
                    m = _OMT_ENTRY_LINE.match(line)
                    if m and len(m.group(1).split()) <= 10:
                        first = m.group(1).split()[0].lower().strip(',;:')
                        if first not in _OMT_BAD_TERM_START and (line[:1].isupper() or column_start):
                            is_entry = True
                            term = m.group(1)
            if is_entry:
                clean = term.strip(' –−-')
                if len(clean) < 2:
                    # an alphabet tab or a running head, not a term
                    column_start = False
                    continue
                if current and len(current['text']) >= 40:
                    blocks.append(current)
                current = {'term': term.strip()[:120], 'text': line, 'page': page_no}
                open_term = '.' not in line
            elif current is not None:
                current['text'] += ' ' + line
            column_start = False
    if current and len(current['text']) >= 40:
        blocks.append(current)
    # keep one block per term/page with the longest body (running heads repeat a term)
    best: dict = {}
    for b in blocks:
        key = (b['term'].lower(), b['page'])
        if key not in best or len(b['text']) > len(best[key]['text']):
            best[key] = b
    return list(best.values())

def _omt_load() -> list[dict]:
    global _omt_cache, _omt_origin
    with _omt_lock:
        if _omt_cache is not None:
            return _omt_cache
        if PdfReader is None:
            raise ValueError('the osteopathic terminology reader is missing from the service image (pypdf)')
        data = _omt_pdf_bytes()
        try:
            reader = PdfReader(__import__('io').BytesIO(data))
            pages = [(i + 1, _omt_page_text(page)) for i, page in enumerate(reader.pages)]
            # skip the title, copyright, committee and introduction pages: the terminology
            # starts at the first page that carries the opening entry
            start = next((i for i, (_n, t) in enumerate(pages)
                          if 'accessory movements. movements' in ' '.join(t.lower().split())), 0)
            pages = pages[start:]
        except Exception as e:  # noqa: BLE001
            raise ValueError(f'the AACOM glossary PDF could not be read ({type(e).__name__}: {e})')
        blocks = _omt_blocks(pages)
        if len(blocks) < 80:
            raise ValueError(f'the AACOM glossary was read but only {len(blocks)} entries were found; '
                             'the PDF layout may have changed')
        _omt_cache = blocks
        roots = [RAW / OMT_RESOURCE] + list(RAW.glob(OMT_RESOURCE + '/get_*/files'))
        _omt_origin = ('the local AACOM PDF' if any(r.exists() for r in roots)
                       else 'the open AACOM PDF (Internet Archive capture)')
        return _omt_cache

def _omt_norm(s: str) -> str:
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()

_OMT_STOP = {'a', 'an', 'the', 'of', 'and', 'or', 'in', 'on', 'for', 'with', 'to', 'is', 'are', 'be',
             'by', 'as', 'at', 'what', 'which', 'how', 'does', 'this', 'that', 'these', 'those'}

def omt_search(query: str = '', limit: int = 6) -> dict:
    blocks = _omt_load()
    q = _omt_norm(query)
    words = [w for w in q.split() if len(w) > 1 and w not in _OMT_STOP]
    if not q:
        terms = [{'term': b['term'], 'page': b['page']} for b in blocks[:80]]
        return {'query': '', 'source': OMT_SOURCE, 'origin': _omt_origin, 'terms': terms,
                'note': 'pass a term or a query to read its definition; the glossary is the nomenclature standard'}
    # "cranial" is indexed under the acronym SBS (sphenobasilar synchondrosis); expand the
    # common full-word forms so a query in the item's own words reaches the glossary term.
    synonyms = {'cranial': ['sbs', 'sphenobasilar'], 'sphenobasilar': ['sbs'],
                'cranium': ['sbs'], 'omt': ['osteopathic', 'manipulative', 'treatment'],
                'hvla': ['high', 'velocity', 'low', 'amplitude']}
    groups = [list(dict.fromkeys([w] + synonyms.get(w, []))) for w in words]

    def score_block(b):
        term = _omt_norm(b['term'])
        body = _omt_norm(b['text'])
        term_present = sum(1 for group in groups if any(w in term for w in group))
        body_present = sum(1 for group in groups if any(w in body for w in group))
        present = max(term_present, body_present)
        if not present:
            return None
        # The fallback (no glossary entry carries every word) otherwise returns an entry for one
        # common word ("anterior") and buries the term under noise; require at least two different
        # query words unless the query itself has only one.
        if len(groups) > 1 and term_present == 0 and body_present < min(2, len(groups)):
            return None
        score = 15.0 * term_present + 2.0 * body_present
        if present == len(groups):
            score += 15.0
        if term_present == len(groups):
            score += 60.0
        if q in term:
            score += 120.0
        core = ' '.join(q.split()[:3])
        if core and core in term:
            score += 80.0
        if q in body:
            score += 10.0
        # A long body that happens to carry every word must not outrank the entry whose own term
        # names the query: the length penalty only breaks ties between body-only matches.
        score -= len(body) / 20000.0
        return score, term_present

    scored = []
    for b in blocks:
        got = score_block(b)
        if got is not None:
            scored.append((got[0], got[1], b))
    if scored:
        tmax = max(tp for _sc, tp, _b in scored)
        if tmax >= 2:
            # an entry whose term carries two of the query's words is the term asked for; entries
            # that merely mention the words in a long body are its noise
            scored = [x for x in scored if x[1] > 0]
        elif tmax >= 1 and len(groups) <= 3:
            scored = [x for x in scored if x[1] > 0]
    scored.sort(key=lambda x: (-x[0], len(x[2]['text'])))
    limit = max(1, min(int(limit or 6), 15))
    hits = []
    for score, _tp, b in scored[:limit]:
        if score <= 0:
            continue
        text = b['text']
        # A catalogue definition is short; a longer block (the abbreviation list appended to the
        # last entry, or a long model) must not read as if it ended: say it was cut.
        definition = text if len(text) <= 1400 else text[:1400] + ' … (definition continues)'
        hits.append({'term': b['term'], 'definition': definition, 'page': b['page']})
    # The glossary answers "what is this term"; an item that names an organ or a region instead
    # ("pancreas", "viscerosomatic level of the stomach", "Chapman point") is answered by the
    # textbooks' tables, and the glossary has no entry for it.  Returning the textbook passages
    # even when no glossary term matched makes the one OMT tool answer that item too, instead of
    # a bare "no glossary term matched" while Savarese's chart holds the row.
    related = _omt_related(query, n=4 if hits else 6)
    if hits:
        note = ('definitions from the AACOM glossary; quote the term and the definition, not a '
                'paraphrase, when the item turns on the nomenclature')
        if related:
            note += ('; related_passages are the osteopathic textbooks\' own text for the same '
                     'term (the motion rule or technique model), each with its source, edition '
                     'and page')
    elif related:
        note = ('no glossary term matched; related_passages are the osteopathic textbooks\' own '
                'text for the same words (an organ, a region or a technique), each with its '
                'source, edition and page. When a chart table is the source, read its row')
    else:
        note = ('no glossary term matched; try the named dysfunction, region or technique '
                '("sacral torsion", "cranial strain", "Fryette", "muscle energy")')
    return {'query': query, 'source': OMT_SOURCE, 'origin': _omt_origin, 'terms': hits,
            'related_passages': related, 'note': note}

def _omt_related(query: str, n: int = 4) -> list[dict]:
    """The Savarese and Foundations passages for an osteopathic term.

    The glossary gives the nomenclature, not the motion rule or the technique positioning that an
    OMT item turns on; those are in the two osteopathic textbooks already in the index.  Returning
    the nearest passages with the definition makes the one OMT tool answer the item's actual
    question.  A failure here never breaks the glossary answer: the term definitions are returned
    alone.
    """
    q = (query or '').strip()
    if not q:
        return []
    words = [w for w in _omt_norm(q).split() if len(w) > 2 and w not in _OMT_STOP]
    out: list[dict] = []
    try:
        c = db()
        for src in ('savarese', 'foundations-omt'):
            try:
                found = search(c, q, source=src, limit=2)
            except (ValueError, sqlite3.Error):
                continue
            for h in found.get('hits', []):
                out.append({'id': h['id'], 'title': h['title'], 'source': h['source'],
                            'source_label': h['source_label'], 'version': h['year'],
                            'license': h['license'], 'section': h['section'],
                            'passage': _section_window(c, h['id'], h['section'], words)
                                        or h['snippet'],
                            'url': h['url']})
        c.close()
    except (sqlite3.Error, OSError):
        return []
    return out[:n]

def _section_window(c: sqlite3.Connection, doc_id: str, heading: str, words: list[str],
                    budget: int = 900) -> str:
    """The stored section's own text around the first query word.

    The search snippet is cut around the first *matched token*, which for a chart is the table's
    heading, not the row the query names: the answer "Pancreas Ribs 7 and 8 ... T7-8 (right)" sat
    300 characters below the snippet's start.  Returning the section text from a little before the
    first query word keeps a table row or the sentence that answers in view.
    """
    try:
        row = c.execute('SELECT text FROM sections WHERE doc_id=? AND heading=?',
                        (doc_id, heading)).fetchone()
    except sqlite3.Error:
        return ''
    if not row:
        return ''
    text = row['text']
    hits = [m.start() for w in words if (m := re.search(re.escape(w), text, re.I))]
    pos = min(hits) if hits else -1
    if pos < 0:
        return text[:budget]
    start = max(0, pos - 120)
    return ('… ' if start else '') + text[start:start + budget]
