# LOINC: laboratory test names and codes.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

# ------------------------------------------------------------------ LOINC
# Laboratory terminology.  The index is built from a LOINC release by
# scripts/build_loinc.py; a chart-review session that has to filter an Observation search by the
# record's own code asks this first instead of guessing one.
LOINC_DB = Path(os.environ.get('MEDREF_LOINC', 'loinc.sqlite'))

LOINC_VERSION = 'release 2.83 (archive 2026-08-19)'

LOINC_LICENSE = ('LOINC licence 5.8 (Regenstrief Institute): free of charge with a LOINC account, '
                 'attribution required, redistribution restricted')

# British spellings a clinician may type for the source's American ones.  This is a spelling fold,
# not a clinical synonym: the term list itself is the release's.
_SPELL = (('haem', 'hem'), ('anaem', 'anem'), ('leuc', 'leuk'), ('oesophag', 'esophag'),
          ('tumour', 'tumor'), ('paediat', 'pediat'), ('foetal', 'fetal'), ('oest', 'est'),
          ('glycaem', 'glycem'), ('caem', 'cem'))

def _ln_norm(s: str | None) -> str:
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9]+', ' ', (s or '').lower())).strip()

def _ln_token(t: str) -> str:
    for a, b in _SPELL:
        if t.startswith(a) and t != b:
            return b + t[len(a):]
    return t

def _ln_rank(row: sqlite3.Row, qn: str, tokens: list[str]) -> float:
    """A match score from the source's own names: exact name, then prefix, then a synonym in
    RELATEDNAMES2, then a phrase inside a name; a common test ahead of a rare one; an ACTIVE term
    ahead of a deprecated one."""
    comp = _ln_norm(row['component'])
    long = _ln_norm(row['long_name'])
    disp = _ln_norm(row['display_name'])
    short = _ln_norm(row['short_name'])
    rel = _ln_norm(row['related'])
    fields = [x for x in (comp, long, disp, short) if x]
    if qn in fields:
        score = 0.0
    elif any(f.startswith(qn) for f in fields):
        score = 8.0
    elif qn in [x.strip() for x in rel.split(';')] or f' {qn} ' in f' {rel} ':
        score = 16.0
    elif any(qn in f for f in fields):
        score = 24.0
    else:
        score = 32.0
    # The initials of the component's words are a name the source itself gives (ESR from
    # Erythrocyte [Sedimentation Rate]); a query that is exactly that acronym ranks at the
    # prefix level rather than as a phrase found somewhere in the text.
    if row['acronym'] and row['acronym'] == ''.join(tokens).upper():
        score = min(score, 8.0)
    blob = ' ' + ' '.join(fields + [rel]) + ' '
    coverage = sum(1 for t in tokens if f' {t} ' in blob) / max(1, len(tokens))
    score += (1.0 - coverage) * 8.0
    try:
        rank = int(row['common_test_rank'] or 0)
    except (TypeError, ValueError):
        rank = 0
    # A common test ahead of a rare one, but the name match stays the first term: a common
    # urinalysis dipstick component must not outrank the "Urinalysis ... panel" its name starts.
    score += min(rank / 100.0, 10.0) if rank else 12.0
    score += {'ACTIVE': 0.0, 'TRIAL': 40.0, 'DISCOURAGED': 50.0, 'DEPRECATED': 60.0}.get(
        (row['status'] or '').upper(), 45.0)
    return score

def _ln_row(row: sqlite3.Row) -> dict:
    related = [x.strip() for x in (row['related'] or '').split(';') if x.strip()]
    return {'code': row['code'], 'long_name': row['long_name'], 'display_name': row['display_name'],
            'component': row['component'], 'property': row['property'], 'time_aspect': row['time_aspect'],
            'system': row['system'], 'scale': row['scale'], 'method': row['method'],
            'class': row['class'], 'status': row['status'], 'units': row['units'],
            'example_units': row['example_units'],
            'common_test_rank': row['common_test_rank'], 'common_order_rank': row['common_order_rank'],
            'version_first': row['version_first'], 'version_last': row['version_last'],
            'also_known_as': related[:18]}

def loinc_lookup(query: str = '', limit: int = 8) -> dict:
    """Resolve a LOINC code, or a test name/synonym/acronym, against the LOINC release."""
    q = (query or '').strip()
    out = {'query': q, 'source': 'LOINC (Regenstrief Institute)', 'version': LOINC_VERSION,
           'license': LOINC_LICENSE, 'matches': []}
    if not q:
        out['note'] = ('Pass a laboratory test name or synonym (parathyroid hormone, ferritin, '
                       'transferrin saturation, hemoglobin A1c) or a LOINC code (2731-8).')
        return out
    if not Path(LOINC_DB).exists():
        out['note'] = ('The LOINC index is not available in this deployment; do not guess a code. '
                       'Use the record\'s own display text to identify the result instead.')
        return out
    limit = max(1, min(int(limit or 8), 25))
    con = sqlite3.connect(f'file:{LOINC_DB}?mode=ro', uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        # A code typed as the query is answered directly; a mistyped code gets the nearest codes.
        if re.fullmatch(r'\d{1,6}-\d', q):
            row = con.execute('SELECT * FROM terms WHERE code=?', (q,)).fetchone()
            if row:
                out['matches'] = [_ln_row(row)]
                out['note'] = ('This is the term with that code. Check the system, scale and method '
                               'against the result before using it.')
                return out
            near = con.execute(
                'SELECT * FROM terms WHERE code LIKE ? ORDER BY common_test_rank DESC, code LIMIT 8',
                (q.split('-')[0][:4] + '%',)).fetchall()
            if near:
                out['matches'] = [_ln_row(r) for r in near]
                out['note'] = (f'No LOINC term has the code {q!r}; these terms have a code near it. '
                               'The record may print a code with a check digit or a panel code.')
                return out
        tokens = [_ln_token(t) for t in re.findall(r'[A-Za-z0-9]+', q.lower())]
        tokens = [t for t in tokens if t]
        if not tokens:
            out['note'] = 'The query has no letters or digits.'
            return out
        # "vasoactive intestinal peptide VIP" is one concept and its own initials.  Read the
        # acronym as the words it stands for instead of as a fourth word to match: otherwise no
        # term carries every word, the exact component names are penalised for the unmatched
        # acronym, and a common unrelated term (BNP for a "peptide" query) ranks first.
        folded = ''
        if len(tokens) > 1:
            for i, t in enumerate(tokens):
                rest = tokens[:i] + tokens[i + 1:]
                if len(t) >= 2 and t.isalpha() and ''.join(x[0] for x in rest) == t:
                    folded = t.upper()
                    tokens = rest
                    break
        qn = ' '.join(tokens)
        match = ' AND '.join(f'"{t}"' for t in tokens)
        cap = 2000 if len(tokens) <= 2 else 800
        rows = list(con.execute(
            'SELECT t.* FROM terms_fts JOIN terms t ON t.rowid=terms_fts.rowid '
            'WHERE terms_fts MATCH ? LIMIT ?', (match, cap)).fetchall())
        mode = 'all the words'
        by_code = {r['code']: r for r in rows}
        acronym = ''.join(tokens).upper()
        if re.fullmatch(r'[A-Za-z]{2,7}', q):
            # The initials of the component's words, built at build time from the source's name.
            for r in con.execute('SELECT * FROM terms WHERE acronym=? ORDER BY common_test_rank '
                                 'DESC, code LIMIT 40', (acronym,)).fetchall():
                by_code.setdefault(r['code'], r)
        if not rows or min((_ln_rank(r, qn, tokens) for r in by_code.values()), default=99) >= 24:
            # No term carries every word well (a common multi-test phrase such as "PT INR", or a
            # query whose words are split across terms): the best partial matches are still better
            # than an empty answer, and the note says which words were found.
            match_or = ' OR '.join(f'"{t}"' for t in tokens)
            for r in con.execute(
                    'SELECT t.* FROM terms_fts JOIN terms t ON t.rowid=terms_fts.rowid '
                    'WHERE terms_fts MATCH ? LIMIT ?', (match_or, cap)).fetchall():
                by_code.setdefault(r['code'], r)
            if not rows:
                mode = 'some of the words'
        rows = list(by_code.values())
        ranked = sorted(rows, key=lambda r: (_ln_rank(r, qn, tokens),
                                             int(r['common_test_rank'] or 10 ** 9), r['code']))
        out['matches'] = [_ln_row(r) for r in ranked[:limit]]
        if not out['matches']:
            first = re.sub(r'[^a-z0-9]', '', tokens[0])[:4]
            near = con.execute(
                'SELECT * FROM terms WHERE lower(component) LIKE ? OR lower(long_name) LIKE ? '
                'ORDER BY common_test_rank DESC, code LIMIT 8',
                (f'%{first}%', f'%{first}%')).fetchall() if first else []
            out['matches'] = [_ln_row(r) for r in near]
            out['note'] = (f'No LOINC term matches {q!r}. LOINC names an observation by its '
                           'component, property, time, system, scale and method, so try the full '
                           'analyte name as the source spells it, without the specimen (for '
                           'example, the expanded words of an abbreviation).'
                           + (' The nearest component names are listed.' if near else ''))
            return out
        used = ('These terms carry ' + mode + ' of the query. The first is the closest match; read '
                'the system, scale and method before choosing, because a mass-concentration and a '
                'moles-concentration term, or a serum and a urine term, are different codes.')
        if mode != 'all the words':
            used = ('No single LOINC term carries every word of the query. ' + used)
        if folded:
            used = (f'The acronym "{folded}" was read as the initials of the query\'s other words, '
                    'not as a separate word to match. ' + used)
        out['note'] = (used + ' The example unit is the unit LOINC lists for the term; LOINC does '
                       'not state a reference range. Use the code to filter the record, then read '
                       'the result\'s own unit and range.')
        if any((m.get('status') or '').upper() == 'TRIAL' for m in out['matches']):
            out['note'] += (' One of these is a TRIAL term: a newer LOINC code that a record or an '
                            'order system may carry for the same analyte. If the ACTIVE code '
                            'returns nothing from the record, try the other codes listed here for '
                            'the same component before concluding the test was not done.')
        return out
    finally:
        con.close()
