# RxNorm: drug names, brands and ingredients.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

RX_DB = Path(os.environ.get('MEDREF_RXNORM', 'rxnorm.sqlite'))

_rx_lock = threading.Lock()

_rx_cache: dict = {}

def rx_lookup(name: str) -> dict | None:
    """RxNorm's own names and ingredients for a drug name.

    RxNorm is the field's drug vocabulary: it joins a brand name to its ingredient(s) and gives
    each name an RxCUI.  It is not a monograph (no dose or interaction); DrugBank and the FDA
    label are.  The database is a blob built from the RxNorm release by scripts/build_rxnorm.py.
    """
    key = norm_name(name)
    if not key or not RX_DB.exists():
        return None
    with _rx_lock:
        if key in _rx_cache:
            return _rx_cache[key]
    result = None
    try:
        c = sqlite3.connect(f'file:{RX_DB}?mode=ro', uri=True, timeout=10)
        c.row_factory = sqlite3.Row
        rows = c.execute(
            'SELECT rxcui,tty,name FROM names WHERE norm=? '
            'ORDER BY CASE tty WHEN "IN" THEN 0 WHEN "PIN" THEN 1 WHEN "BN" THEN 2 ELSE 3 END LIMIT 12',
            (key,)).fetchall()
        if not rows:
            rows = c.execute('SELECT rxcui,tty,name FROM names WHERE norm LIKE ? '
                             'ORDER BY length(norm) LIMIT 12', (key + '%',)).fetchall()
        matches, seen = [], set()
        for r in rows:
            if r['rxcui'] in seen:
                continue
            seen.add(r['rxcui'])
            ings = [x['name'] for x in c.execute(
                'SELECT n.name FROM ingredients i JOIN names n ON n.rxcui=i.ing AND n.tty IN ("IN","PIN","MIN") '
                'WHERE i.rxcui=? GROUP BY n.rxcui ORDER BY n.name', (r['rxcui'],)).fetchall()]
            if not ings and r['tty'] not in ('IN', 'PIN', 'MIN'):
                # A synonym (diclofenamide) or a brand shares its RxCUI with the ingredient it
                # names (dichlorphenamide).  Without the ingredient, the FDA label lookup in
                # drug_profile searched the synonym only, found no label, and the profile lost
                # the contraindications the label states under the U.S. ingredient name.
                ings = [x['name'] for x in c.execute(
                    'SELECT name FROM names WHERE rxcui=? AND tty IN ("IN","PIN","MIN") '
                    'GROUP BY rxcui ORDER BY length(name)', (r['rxcui'],)).fetchall()]
            matches.append({'rxcui': r['rxcui'], 'name': r['name'], 'tty': r['tty'], 'ingredients': ings})
        release = c.execute('SELECT value FROM meta WHERE key="release"').fetchone()
        license_ = c.execute('SELECT value FROM meta WHERE key="license"').fetchone()
        c.close()
        result = {'query': name, 'release': release['value'] if release else '',
                  'license': license_['value'] if license_ else '',
                  'matches': matches[:6]}
    except sqlite3.Error:
        result = None
    with _rx_lock:
        if len(_rx_cache) > 512:
            _rx_cache.clear()
        _rx_cache[key] = result
    return result

def rx_suggest(name: str, n: int = 6) -> list[str]:
    """The nearest RxNorm names for a name no source holds, so a miss can be acted on.

    A misspelling or a name in another language is common ("Simvatan", "Brufen" before the
    retired-name fold); returning the nearest names turns a failed call into a second attempt.
    The scan is bounded to the first-letter block and only runs for a name that matched nothing.
    """
    key = norm_name(name)
    if not key or not RX_DB.exists():
        return []
    try:
        c = sqlite3.connect(f'file:{RX_DB}?mode=ro', uri=True, timeout=10)
        c.row_factory = sqlite3.Row
        rows = c.execute('SELECT DISTINCT name FROM names WHERE norm LIKE ? LIMIT 30000',
                         (key[:1] + '%',)).fetchall()
        c.close()
    except sqlite3.Error:
        return []
    cands = [r['name'] for r in rows if r['name']]
    close = difflib.get_close_matches(name, cands, n=n, cutoff=0.55)
    if not close:
        close = difflib.get_close_matches(key, [norm_name(x) for x in cands], n=n, cutoff=0.6)
        by_norm = {}
        for x in cands:
            by_norm.setdefault(norm_name(x), x)
        close = [by_norm[k] for k in close if k in by_norm]
    return close[:n]

def rx_document(rx: dict) -> dict | None:
    """The RxNorm identity of a name as a document, so even an unmonographed name answers."""
    if not rx or not rx.get('matches'):
        return None
    lines = []
    for m in rx['matches']:
        line = f"{m['name']} — RxCUI {m['rxcui']} ({m['tty']})"
        if m['ingredients']:
            line += '; ingredient(s): ' + ', '.join(m['ingredients'])
        lines.append(line)
    return {'id': 'rxnorm:' + rx['matches'][0]['rxcui'], 'title': rx['query'],
            'subtitle': 'RxNorm drug names and ingredients',
            'source': 'rxnorm', 'source_label': 'RxNorm (U.S. National Library of Medicine)',
            'year': rx.get('release', '').replace('RxNorm_full_', '').replace('.zip', ''),
            'license': rx.get('license', ''), 'url': 'https://www.nlm.nih.gov/research/umls/rxnorm/',
            'sections': [{'heading': 'RxNorm identity', 'text': '\n'.join(lines)}]}
