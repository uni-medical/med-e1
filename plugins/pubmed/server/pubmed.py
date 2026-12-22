# PubMed: E-utilities search and fetch, records by PMID, PMC and NCBI Bookshelf ids, PMC full text.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

import bookshelf  # noqa: E402  (pubmed/server/bookshelf.py)

# ------------------------------------------------------------------ PubMed records by id
_EXTERNAL_ID = re.compile(r'^(?:(pubmed|pmid|statpearls|bookshelf|nbk)\s*[:\s/]\s*)?(NBK\d+|\d{6,9})$', re.I)

_PMC_ID = re.compile(r'^(?:pmc\s*[:\s/]\s*)?(PMC\d+)$', re.I)

def _parse_external_id(doc_id: str):
    """`pmid:12345678`, `pubmed:NBK532913`, `NBK532913`, `12345678`: a PubMed record or a chapter."""
    s = (doc_id or '').strip().strip('`').strip()
    m = _EXTERNAL_ID.match(s)
    if m:
        ident = m.group(2)
        return ('nbk', ident.upper()) if ident.upper().startswith('NBK') else ('pmid', ident)
    m = _PMC_ID.match(s)
    if m:
        return ('pmc', m.group(1).upper())
    return None

def _pmc_to_pmid(pmcid: str) -> str:
    """The PMID of a PubMed Central article, from NCBI's id converter.

    pubmed_search prints `PMC6512461` beside the PMID; a session that passes the PMC id to
    get_reference must get the article, not "no document".
    """
    try:
        d = json.loads(http_text('https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/'
                                 f'?ids={urllib.parse.quote(pmcid)}&format=json&tool=medref',
                                 timeout=10, attempts=1))
    except Exception:  # noqa: BLE001
        return ''
    for rec in d.get('records') or []:
        if rec.get('pmid'):
            return str(rec['pmid'])
    return ''

def get_external(doc_id: str, section: str = '', max_chars: int = 60000) -> dict | None:
    """A PubMed journal article or NCBI Bookshelf chapter, read by its PMID or NBK accession.

    pubmed_search prints both ids; a session that copies one into get_reference gets the record,
    its abstract and, for an open-access article, the full-text passages that match the section
    filter, instead of "no document".
    """
    parsed = _parse_external_id(doc_id)
    if not parsed:
        return None
    kind, ident = parsed
    rec = None
    if kind == 'pmc':
        pmid = _pmc_to_pmid(ident)
        if pmid:
            return get_external('pmid:' + pmid, section, max_chars)
        ft = _pmc_full_text(ident, _query_terms(section) if section else [])
        if ft and ft.get('passages'):
            return {'id': ident, 'title': ident, 'subtitle': '', 'source': 'pmc',
                    'source_label': 'PubMed Central (NLM)', 'kind': 'article', 'year': '',
                    'license': ft.get('license', ''), 'url': ft.get('url', ''),
                    'sections_total': len(ft['passages']),
                    'sections': [{'heading': p.get('section', 'Text'), 'text': p.get('text', '')}
                                 for p in ft['passages']],
                    'note': 'the open-access full-text passages, read from ' + ft.get('origin', 'PubMed Central') +
                            ('; the PMID could not be resolved' if not section else '')}
        # The article exists in PMC but neither NCBI nor Europe PMC serves a machine-readable
        # body (the publisher deposited only the record).  Say that plainly: a retry with
        # another section word cannot succeed, and a bare "no document" reads like a bad id.
        return {'id': f'pmc:{ident}', 'title': ident, 'subtitle': 'PubMed Central article',
                'source': 'pmc', 'source_label': 'PubMed Central (NLM)', 'kind': 'article',
                'year': '', 'license': '', 'url': f'https://pmc.ncbi.nlm.nih.gov/articles/{ident}/',
                'sections_total': 0, 'sections': [],
                'note': (f'PubMed Central holds no machine-readable full text for {ident} '
                         '(the publisher deposited only the record), and the PMID could not be '
                         'resolved to a PubMed record; read the article from its journal')}
    if kind == 'nbk':
        # Look the record up first: only a StatPearls chapter is read live (CC BY 4.0), and the
        # record's book tells us whether the NBK belongs to it.  Other Bookshelf books keep their
        # own terms and are returned as the PubMed record only.
        ids: list[str] = []
        try:
            ids = _esearch_ids(f'{ident}[bookaccession]', '', 5)
            if ids:
                recs = _fetch_records([ids[0]])
                rec = recs[0] if recs else None
        except Exception:  # noqa: BLE001 (the chapter may still be readable)
            rec = None
        if rec is None or 'statpearls' in (rec.get('book') or '').lower():
            try:
                chapter_doc = bookshelf.chapter(ident, budget=50)
            except Exception:  # noqa: BLE001 (the abstract is still worth returning)
                chapter_doc = None
            if chapter_doc:
                sel = bookshelf.select(chapter_doc, section, max_chars)
                year = chapter_doc.get('updated') or ''
                out = {'id': f'bookshelf:{ident}', 'title': chapter_doc['title'],
                       'subtitle': 'StatPearls chapter (NCBI Bookshelf)',
                       'source': 'statpearls',
                       'source_label': 'StatPearls [Internet] (NCBI Bookshelf)',
                       'kind': 'book chapter', 'year': year, 'license': chapter_doc['license'],
                       'url': chapter_doc['url'],
                       'sections_total': len(chapter_doc['sections']),
                       'returned_chars': sel['returned_chars'], 'sections': sel['sections']}
                if section and not sel['sections']:
                    out['headings'] = sel['headings'][:60]
                note = (f'full chapter text, last updated {year or "as the chapter states"}; read from the '
                        f'Internet Archive capture of {chapter_doc["capture_date"]} of the NCBI Bookshelf '
                        f'page; licence {chapter_doc["license"]}. The chapter is the review text, not a '
                        f'summary: quote its wording for the fact the question turns on')
                if sel['note']:
                    note = sel['note'] + '; ' + note
                out['note'] = note
                return out
        if rec is None:
            if ident.upper() == 'NBK430685':
                raise ValueError('NBK430685 is the whole StatPearls book, not a chapter: search the '
                                 'index with search_medical_references and pass the statpearls:article-… '
                                 'id of a hit, or pass a chapter accession (NBK… from pubmed_search)')
            raise ValueError(f'no PubMed record for book chapter `{ident}`; call pubmed_search '
                             f'with the topic instead')
        pmid = rec.get('pmid') or (ids[0] if ids else '')
    else:
        pmid = ident
        recs = _fetch_records([pmid])
        rec = recs[0] if recs else None
        if not rec:
            raise ValueError(f'PubMed has no record for `{doc_id}`; check the PMID, or call pubmed_search')
    sections = []
    got_full_text = False
    if rec.get('abstract'):
        sections.append({'heading': 'Abstract', 'text': rec['abstract']})
    if section:
        needle = _norm_match(section)
        chosen = [s for s in sections if needle in _norm_match(s['heading']) or needle in _norm_match(s['text'])]
        if chosen:
            sections = chosen
    # Read the open-access full text when the article has one, with or without a section filter.
    # A record with no abstract would otherwise be returned as "the PubMed record has no abstract"
    # even though the whole article is readable in PubMed Central, and a session can spend many
    # turns trying to reach it.  Without a filter the opening paragraphs are returned; the call
    # already has the article.
    ft = None
    if rec.get('pmcid'):
        try:
            ft = _pmc_full_text(rec['pmcid'], _query_terms(section) if section else [])
        except Exception:  # noqa: BLE001 (the abstract is still worth returning)
            ft = None
        if ft and ft.get('passages'):
            sections = sections + [{'heading': 'Full text: ' + p['section'], 'text': p['text']}
                                   for p in ft['passages']]
            rec['full_text_url'] = ft.get('url', '')
            rec['full_text_license'] = ft.get('license', '')
            got_full_text = True
            if section and not ft.get('matched'):
                rec['full_text_note'] = ('no paragraph of the open-access full text carries the '
                                         'filter words; the opening paragraphs are shown instead')
            if ft.get('origin') and ft['origin'] != 'PubMed Central':
                rec['full_text_note'] = ((rec.get('full_text_note') + '; ') if rec.get('full_text_note') else '') + \
                    'read from ' + ft['origin']
    max_chars = max(1000, min(int(max_chars or 60000), 200000))
    out, total = [], 0
    for s in sections:
        t = s['text']
        if total + len(t) > max_chars:
            t = t[:max(0, max_chars - total)]
        if t:
            out.append({'heading': s['heading'], 'text': t})
            total += len(t)
    book = rec.get('kind') == 'book chapter'
    url = rec.get('full_text_url') or rec.get('url') or ''
    title = rec.get('title') or ''
    if rec.get('book'):
        title = title or rec['book']
    if book:
        note = ('the PubMed record and abstract; the full StatPearls chapter could not be read from the '
                'archived NCBI Bookshelf page just now (no readable capture, or the archive was busy). Try '
                'get_reference again later, or read another chapter on the topic')
    elif got_full_text:
        note = ('the PubMed record, its abstract and ' +
                ('the matching passages' if section else 'the opening paragraphs') +
                ' of the open-access full text')
    else:
        note = ('the PubMed record and its abstract' if rec.get('abstract')
                else 'the PubMed record (PubMed has no abstract for this article)')
        if rec.get('pmcid'):
            note += (f'; PubMed Central holds no machine-readable full text for {rec["pmcid"]} '
                     '(the publisher deposited only the record), so read the article from its journal')
        else:
            note += '; the article has no open-access PubMed Central full text'
    if rec.get('full_text_note'):
        note += '; ' + rec['full_text_note']
    return {'id': f'pubmed:{rec.get("pmid", "")}', 'title': title or ident,
            'subtitle': rec.get('journal') or rec.get('book') or '',
            'source': 'pubmed', 'source_label': 'PubMed (U.S. National Library of Medicine)',
            'kind': rec.get('kind', 'journal article'), 'year': rec.get('year', ''),
            'license': rec.get('full_text_license') or ('NLM Terms and Conditions; the abstract as PubMed publishes it'),
            'url': url, 'sections_total': len(sections), 'returned_chars': total, 'sections': out,
            'note': note}

# ------------------------------------------------------------------ live PubMed
_key_cache: str | None | bool = False

def ncbi_key() -> str:
    global _key_cache
    if _key_cache is not False:
        return _key_cache or ''
    _key_cache = os.environ.get('NCBI_API_KEY', '').strip()
    if _key_cache:
        return _key_cache
    try:
        # A key file may also sit in $MEDREF_RAW/ncbi-api-key/ (or its get_<n>/files/).
        cand = list(RAW.glob('ncbi-api-key/*')) + list(RAW.glob('ncbi-api-key/get_*/files/*'))
        cand = [p for p in cand if p.is_file() and p.stat().st_size < 4096
                and p.name.lower() not in ('readme.md', 'files_checksum')]
        cand.sort(key=lambda p: (0 if 'key' in p.name.lower() else 1, len(p.name)))
        if cand:
            _key_cache = cand[0].read_text().strip()
    except OSError:
        _key_cache = ''
    return _key_cache or ''

_ncbi_lock = threading.Lock()

_ncbi_last = 0.0

def _ncbi_throttle() -> None:
    """Keep all sessions together under NCBI's 10 requests a second when the service holds a key."""
    global _ncbi_last
    with _ncbi_lock:
        now = time.monotonic()
        wait = 0.11 - (now - _ncbi_last)
        if wait > 0:
            time.sleep(wait)
        _ncbi_last = time.monotonic()

def _first_text(root, paths: list[str]) -> str:
    for path in paths:
        el = root.find(path)
        if el is not None:
            text = _txt_el(el)
            if text:
                return text
    return ''

def _pubmed_record(art) -> dict | None:
    """One PubMed record, journal article or book chapter (StatPearls on NCBI Bookshelf)."""
    if art.tag == 'PubmedArticle':
        pmid = art.findtext('.//MedlineCitation/PMID') or art.findtext('.//PMID') or ''
        title = _first_text(art, ['.//Article/ArticleTitle', './/ArticleTitle'])
        journal = _first_text(art, ['.//Journal/Title'])
        year = _first_text(art, ['.//JournalIssue/PubDate/Year', './/JournalIssue/PubDate/MedlineDate'])
        abstract = ' '.join(
            ((a.get('Label') + ': ') if a.get('Label') else '') + _txt_el(a)
            for a in art.findall('.//Abstract/AbstractText') if _txt_el(a))
        authors = []
        for a in art.findall('.//AuthorList/Author')[:6]:
            n = ' '.join(x for x in (a.findtext('ForeName'), a.findtext('LastName')) if x)
            if n:
                authors.append(n)
        ids = {i.get('IdType'): (i.text or '') for i in art.findall('.//PubmedData/ArticleIdList/ArticleId')}
        return {'pmid': pmid, 'title': title, 'journal': journal, 'year': year,
                'authors': authors, 'abstract': abstract, 'kind': 'journal article',
                'doi': ids.get('doi', ''), 'pmcid': ids.get('pmc', ''),
                'url': f'https://pubmed.ncbi.nlm.nih.gov/{pmid}/'}
    if art.tag == 'PubmedBookArticle':
        pmid = art.findtext('.//BookDocument/PMID') or ''
        title = _first_text(art, ['.//BookDocument/ArticleTitle', './/ArticleTitle'])
        book = _first_text(art, ['.//Book/BookTitle', './/BookDocument/Book/BookTitle'])
        year = _first_text(art, ['.//Book/PubDate/Year', './/BookDocument/Book/PubDate/Year',
                                 './/BookDocument/PubDate/Year'])
        abstract = ' '.join(
            ((a.get('Label') + ': ') if a.get('Label') else '') + _txt_el(a)
            for a in art.findall('.//BookDocument/Abstract/AbstractText') if _txt_el(a))
        authors = []
        for a in art.findall('.//BookDocument/AuthorList/Author')[:6]:
            n = ' '.join(x for x in (a.findtext('ForeName'), a.findtext('LastName')) if x)
            if n:
                authors.append(n)
        ids = {i.get('IdType'): (i.text or '') for i in art.findall('.//BookDocument/ArticleIdList/ArticleId')}
        nbk = ids.get('bookaccession', '')
        return {'pmid': pmid, 'title': title, 'journal': book or 'NCBI Bookshelf',
                'year': year, 'authors': authors, 'abstract': abstract, 'kind': 'book chapter',
                'book': book, 'nbk': nbk,
                'url': f'https://www.ncbi.nlm.nih.gov/books/{nbk}/' if nbk else f'https://pubmed.ncbi.nlm.nih.gov/{pmid}/'}
    return None

def _query_terms(q: str) -> list[str]:
    return [t for t in re.findall(r'[a-z0-9]+', (q or '').lower()) if len(t) > 2 and t not in STOP]

def _record_matches(rec: dict, terms: list[str], need: int = 2) -> bool:
    """Whether a record actually carries the question's terms, not just one common word."""
    text = ' '.join(str(rec.get(k) or '') for k in ('title', 'abstract', 'book', 'journal')).lower()
    return sum(1 for t in terms if t in text) >= need

def _pmc_full_text(pmcid: str, terms: list[str], max_passages: int = 3,
                   max_chars: int = 1200) -> dict | None:
    """The paragraphs of an open-access PubMed Central article.

    Terms select the paragraphs; without terms the opening paragraphs are returned.  When the
    article has no body in NCBI's copy, Europe PMC is tried for the same JATS before giving up,
    and the result says why there is no text instead of looking like a failed search.
    """
    cache_key = 'ft:' + pmcid + '|' + ','.join(sorted(terms))
    cached = _cache_get(cache_key)
    if isinstance(cached, dict):
        return cached
    key = ncbi_key()
    params = {'db': 'pmc', 'id': pmcid.replace('PMC', ''), 'retmode': 'xml', 'tool': 'medref'}
    if key:
        params['api_key'] = key
    _ncbi_throttle()
    url = f'https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/'
    try:
        xml = http_text('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?' +
                        urllib.parse.urlencode(params), timeout=35)
        res = _jats_select(_jats_article(xml), terms, url=url, origin='PubMed Central',
                           max_passages=max_passages, max_chars=max_chars)
    except Exception:  # noqa: BLE001 (Europe PMC may still answer)
        res = None
    if res and res.get('passages'):
        _cache_put(cache_key, res)
        return res
    alt = (_europepmc_full_text(pmcid, terms, max_passages, max_chars)
           if '_europepmc_full_text' in globals() else None)
    if alt and alt.get('passages'):
        _cache_put(cache_key, alt)
        return alt
    out = res or alt
    if isinstance(out, dict):
        _cache_put(cache_key, out)
    return out

_ncbi_cache: collections.OrderedDict = collections.OrderedDict()

_ncbi_cache_lock = threading.Lock()

def _cache_get(key: str):
    with _ncbi_cache_lock:
        v = _ncbi_cache.get(key)
        if v is not None:
            _ncbi_cache.move_to_end(key)
        return v

def _cache_put(key: str, value, keep: int = 400) -> None:
    """Concurrent sessions ask the same literature question many times; keep the answers."""
    with _ncbi_cache_lock:
        _ncbi_cache[key] = value
        _ncbi_cache.move_to_end(key)
        while len(_ncbi_cache) > keep:
            _ncbi_cache.popitem(last=False)

def _esearch_ids(term: str, years: str = '', retmax: int = 5) -> list[str]:
    """PubMed ids for one query, from the in-memory cache or from E-utilities."""
    key = f's:{term}|{years}|{retmax}'
    cached = _cache_get(key)
    if cached is not None:
        return cached
    params = {'db': 'pubmed', 'term': term, 'retmode': 'json', 'retmax': str(retmax),
              'sort': 'relevance', 'tool': 'medref'}
    if years:
        m = re.match(r'^\s*(\d{4})\s*(?:[-–]\s*(\d{4}))?\s*$', str(years))
        if m:
            params['mindate'] = m.group(0).split('-')[0].strip()
            params['maxdate'] = (m.group(2) or m.group(1)).strip()
            params['datetype'] = 'pdat'
    key_text = ncbi_key()
    if key_text:
        params['api_key'] = key_text
    _ncbi_throttle()
    try:
        res = http_json('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?' +
                        urllib.parse.urlencode(params))
    except urllib.error.HTTPError:
        # E-utilities answers 400 for a query its parser rejects and a 5xx for a gateway fault
        # (a long query can produce a persistent 500).  Treat any HTTP failure as "no ids for this
        # form" so the caller tries its broader forms and then Europe PMC, instead of failing the
        # whole tool: a 400 would otherwise end a literature search that has other routes.
        return []
    except (urllib.error.URLError, ConnectionError):
        return []
    ids = (res.get('esearchresult') or {}).get('idlist') or []
    _cache_put(key, ids)
    return ids

def _fetch_records(ids: list[str]) -> list[dict]:
    """The PubMed records for a set of ids, from the in-memory cache or from E-utilities."""
    if not ids:
        return []
    key = 'f:' + ','.join(ids)
    cached = _cache_get(key)
    if cached is not None:
        return [dict(r) for r in cached]
    ep = {'db': 'pubmed', 'id': ','.join(ids), 'retmode': 'xml', 'tool': 'medref'}
    key_text = ncbi_key()
    if key_text:
        ep['api_key'] = key_text
    _ncbi_throttle()
    try:
        xml = http_text('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?' +
                        urllib.parse.urlencode(ep))
    except (urllib.error.HTTPError, urllib.error.URLError, ConnectionError):
        # The ids were found but their records could not be fetched: return nothing so `pubmed`
        # asks Europe PMC for the same query instead of ending the call with an HTTPError.
        return []
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return []
    out = [rec for rec in (_pubmed_record(art) for art in root) if rec]
    _cache_put(key, out)
    return out
