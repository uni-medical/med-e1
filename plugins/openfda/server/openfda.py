# openFDA: live drug labels and the enforcement file (recalls, withdrawals, safety alerts).
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

# ------------------------------------------------------------------ live FDA label (openFDA)
_ofda_cache: str | None | bool = False

def openfda_key() -> str:
    global _ofda_cache
    if _ofda_cache is not False:
        return _ofda_cache or ''
    _ofda_cache = os.environ.get('OPENFDA_API_KEY', '').strip()
    if _ofda_cache:
        return _ofda_cache
    try:
        cand = list(RAW.glob('openfda-api-key/*')) + list(RAW.glob('openfda-api-key/get_*/files/*'))
        cand = [p for p in cand if p.is_file() and p.stat().st_size < 4096
                and p.name.lower() not in ('readme.md', 'files_checksum')]
        cand.sort(key=lambda p: (0 if 'key' in p.name.lower() else 1, len(p.name)))
        if cand:
            _ofda_cache = cand[0].read_text().strip()
    except OSError:
        _ofda_cache = ''
    return _ofda_cache or ''

OFDA_FIELDS = [
    ('Indications and usage', 'indications_and_usage'),
    ('Dosage and administration', 'dosage_and_administration'),
    ('Contraindications', 'contraindications'),
    ('Warnings and precautions', 'warnings_and_cautions'),
    ('Boxed warning', 'boxed_warning'),
    ('Drug interactions', 'drug_interactions'),
    ('Adverse reactions', 'adverse_reactions'),
    ('Use in specific populations', 'use_in_specific_populations'),
    ('Pregnancy', 'pregnancy'),
    ('Overdosage', 'overdosage'),
]

def openfda_label(name: str, focus: str = '', budget: int = 9000) -> dict | None:
    """The current FDA label for a drug from openFDA, when the October DailyMed slice has none."""
    key = openfda_key()
    for field in ('openfda.generic_name', 'openfda.brand_name'):
        params = {'search': f'{field}:"{name}"', 'limit': '1'}
        if key:
            params['api_key'] = key
        url = 'https://api.fda.gov/drug/label.json?' + urllib.parse.urlencode(params)
        try:
            data = http_json(url, timeout=20)
        except Exception:  # noqa: BLE001  (404 means no label under that field)
            continue
        results = data.get('results') or []
        if not results:
            continue
        r = results[0]
        keys = FOCUS.get(focus.strip().lower(), FOCUS['all'])
        sections, total = [], 0
        for label, f in OFDA_FIELDS:
            if keys and not any(k in label.lower() for k in keys):
                continue
            vals = r.get(f)
            if not vals:
                continue
            text = ' '.join(clean_text(v) for v in vals)
            if not text:
                continue
            if total + len(text) > budget:
                text = text[:max(0, budget - total)]
            if text:
                sections.append({'heading': label, 'text': text})
                total += len(text)
            if total >= budget:
                break
        if not sections:
            return None
        of = r.get('openfda') or {}
        title = (of.get('brand_name') or [name])[0]
        generic = (of.get('generic_name') or [name])[0]
        return {'id': 'openfda:' + (r.get('id') or title), 'title': title, 'subtitle': generic,
                'source': 'openfda', 'source_label': 'openFDA drug label (U.S. Food and Drug Administration)',
                'year': (r.get('effective_time') or '')[:4], 'license': 'U.S. Government work (public domain)',
                'url': 'https://api.fda.gov/drug/label.json', 'sections': sections}
    return None

# ------------------------------------------------------------ live FDA enforcement (openFDA)
# The FDA's enforcement reports are the public record of a drug, supplement or product that has
# been recalled, withdrawn or made the subject of a safety alert.  A person may name a product
# that has no DrugBank entry and no label (a supplement, a foreign brand, a compounded or
# tainted product); the enforcement record is then the fact that identifies it.  The source is
# openFDA's drug enforcement endpoint (U.S. Government work, public domain); the key is the same
# one the label fallback uses (OPENFDA_API_KEY or a key file under MEDREF_RAW).  A miss is an
# answer ("no enforcement record"), never evidence that the product is safe: the endpoint covers
# FDA-regulated products in the U.S. only.
_ENF_CACHE: dict[str, dict] = {}

_ENF_LOCK = threading.Lock()

_ENF_LAST_UPDATED = ''

_ENF_FIELDS = [
    ('Product', 'product_description'),
    ('Reason for recall', 'reason_for_recall'),
    ('Classification', 'classification'),
    ('Status', 'status'),
    ('Report date', 'report_date'),
    ('Recalling firm', 'recalling_firm'),
    ('Distribution', 'distribution_pattern'),
    ('Product type', 'product_type'),
    ('Voluntary or mandated', 'voluntary_mandated'),
    ('Lot / code information', 'code_info'),
]

def _enf_search(term: str, field: str, key: str, limit: int = 100) -> list[dict]:
    # openFDA's search is a query language: a quote or backslash in a product name would end the
    # phrase and turn the rest into syntax.  Keep the words and drop the syntax characters.
    term = re.sub(r'["\\]', ' ', str(term or ''))[:120].strip()
    if not term:
        return []
    params = {'search': f'{field}:"{term}"', 'limit': str(limit)}
    if key:
        params['api_key'] = key
    url = 'https://api.fda.gov/drug/enforcement.json?' + urllib.parse.urlencode(params)
    try:
        data = http_json(url, timeout=20)
    except Exception:  # noqa: BLE001  (404 is "no record under that field")
        return []
    global _ENF_LAST_UPDATED
    try:
        _ENF_LAST_UPDATED = str((data.get('meta') or {}).get('last_updated') or '')
    except Exception:  # noqa: BLE001
        pass
    return data.get('results') or []

def openfda_enforcement(name: str, limit: int = 6) -> dict:
    """FDA enforcement records whose product description or label names match `name`."""
    name = ' '.join(str(name or '').split())
    if not name:
        return {'query': name, 'records': [], 'total': 0,
                'source': 'openFDA drug enforcement (U.S. Food and Drug Administration)',
                'last_updated': '', 'license': 'U.S. Government work (public domain)',
                'url': 'https://api.fda.gov/drug/enforcement.json'}
    ck = name.lower()
    with _ENF_LOCK:
        hit = _ENF_CACHE.get(ck)
    if hit is not None:
        return hit
    key = openfda_key()
    results: list[dict] = []
    seen: set[str] = set()
    # The product description is what names a supplement or a foreign brand; the linked label
    # names catch a generic or brand name on an FDA-approved product.
    for field in ('product_description', 'openfda.generic_name', 'openfda.brand_name'):
        for r in _enf_search(name, field, key):
            rid = str(r.get('event_id') or r.get('recall_number') or id(r))
            if rid in seen:
                continue
            seen.add(rid)
            results.append(r)
        if results:
            break
    # A supplement or tainted product often shares only a word of its name; keep a record only
    # when every word of the query appears in the product description, so "silintan 25" and a
    # generic stem still match but an unrelated firm's product does not.
    words = [w for w in re.split(r'[^a-z0-9]+', ck) if len(w) > 2]
    if words:
        exact = [r for r in results
                 if all(w in (str(r.get('product_description') or '') + ' '
                              + ' '.join((r.get('openfda') or {}).get('generic_name') or [])
                              + ' ' + ' '.join((r.get('openfda') or {}).get('brand_name') or [])).lower()
                            for w in words)]
        if exact:
            results = exact
    results.sort(key=lambda r: str(r.get('report_date') or ''), reverse=True)
    records = []
    for r in results[:max(1, min(int(limit or 6), 20))]:
        rec = {}
        for label, f in _ENF_FIELDS:
            v = r.get(f)
            if not v:
                continue
            if isinstance(v, list):
                v = '; '.join(str(x) for x in v[:4])
            rec[label] = clean_text(v)
        rec['recall_number'] = r.get('recall_number') or ''
        of = r.get('openfda') or {}
        if of.get('product_ndc'):
            rec['NDC'] = ', '.join(str(x) for x in of['product_ndc'][:4])
        records.append(rec)
    out = {'query': name, 'records': records, 'total': len(results),
           'source': 'openFDA drug enforcement (U.S. Food and Drug Administration)',
           'last_updated': _ENF_LAST_UPDATED,
           'license': 'U.S. Government work (public domain)',
           'url': 'https://api.fda.gov/drug/enforcement.json'}
    with _ENF_LOCK:
        if len(_ENF_CACHE) < 500:
            _ENF_CACHE[ck] = out
    return out

def enforcement_document(name: str, budget: int = 9000) -> dict | None:
    """An FDA enforcement answer as one get_reference-shaped document, for drug_profile."""
    enf = openfda_enforcement(name)
    if not enf.get('records'):
        return None
    lines = []
    for i, rec in enumerate(enf['records'], 1):
        title = rec.get('Product') or rec.get('recall_number') or f'record {i}'
        body = '\n'.join(f'{k}: {v}' for k, v in rec.items() if k != 'Product')
        lines.append({'heading': f'{i}. {title}'.strip(), 'text': body})
    total = 0
    sections = []
    for s in lines:
        if total + len(s['text']) > budget:
            s['text'] = s['text'][:max(0, budget - total)]
        if s['text']:
            sections.append(s)
            total += len(s['text'])
        if total >= budget:
            break
    first = enf['records'][0]
    return {'id': 'openfda-enforcement:' + (first.get('recall_number') or str(enf['total'])),
            'title': first.get('Product') or f'FDA enforcement records for {name}',
            'subtitle': 'FDA enforcement reports (recalls, market withdrawals, safety alerts)',
            'source': 'openfda', 'source_label': 'openFDA drug enforcement (U.S. Food and Drug Administration)',
            'year': (first.get('Report date') or '')[:4],
            'license': 'U.S. Government work (public domain)',
            'url': 'https://api.fda.gov/drug/enforcement.json', 'sections': sections}

def clean_text(v) -> str:
    if isinstance(v, list):
        v = ' '.join(str(x) for x in v)
    s = re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', str(v))
    s = re.sub(r'(?i)<br\s*/?>|</p>|</li>|</h[1-6]>', ' ', s)
    s = re.sub(r'<[^>]+>', ' ', s)
    return ' '.join(s.split())
