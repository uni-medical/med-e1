# Europe PMC: search and open full text, the second literature source.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

def _europepmc_full_text(pmcid: str, terms: list[str], max_passages: int = 3,
                         max_chars: int = 1200) -> dict | None:
    """A JATS full text from Europe PMC, the open bibliographic service that mirrors PMC.

    NCBI's efetch serves no body for some articles whose full text is free on the PMC site (the
    publisher deposited it as a scanned or publisher-formatted copy).  Europe PMC's REST service
    returns the same JATS for the articles it has, so it is the second source for the same text.
    """
    try:
        xml = http_text('https://www.ebi.ac.uk/europepmc/webservices/rest/' +
                        urllib.parse.quote(pmcid) + '/fullTextXML', timeout=12, attempts=1)
    except Exception:  # noqa: BLE001 (the caller still has the PubMed record)
        return None
    return _jats_select(_jats_article(xml), terms,
                        url=f'https://europepmc.org/article/PMC/{pmcid}', origin='Europe PMC',
                        max_passages=max_passages, max_chars=max_chars)

EPMC_TYPES = {
    'guideline': '(PUB_TYPE:"guideline" OR PUB_TYPE:"practice guideline")',
    'review': 'PUB_TYPE:"review"',
    'systematic-review': 'PUB_TYPE:"systematic review"',
    'meta-analysis': 'PUB_TYPE:"meta-analysis"',
    'rct': 'PUB_TYPE:"randomized controlled trial"',
}

def _europepmc_search(q: str, years: str = '', max_results: int = 5,
                      article_type: str = '') -> list[dict]:
    """Records from Europe PMC, the open bibliographic index that mirrors PubMed and adds
    preprints, Agricola and the open-access full texts.

    It is the second literature source: PubMed's E-utilities answer first, and when every
    broadening of the query returns no record, the same query is asked of Europe PMC before the
    tool reports that the literature is silent.  The records carry PMID/PMCID when they have one,
    so get_reference and the PMC full-text path work on them unchanged.
    """
    terms = [t for t in re.findall(r'[A-Za-z0-9][A-Za-z0-9\'\-]*', q or '') if t]
    if not terms:
        return []
    query = ' AND '.join('"' + t.replace('"', '') + '"' if ' ' in t else t for t in terms)
    if article_type and article_type in EPMC_TYPES:
        query += ' AND ' + EPMC_TYPES[article_type]
    if years:
        ys = re.findall(r'\d{4}', years)
        if len(ys) == 2:
            query += f' AND (FIRST_PDATE:[{ys[0]}-01-01 TO {ys[1]}-12-31])'
        elif ys:
            query += f' AND (FIRST_PDATE:[{ys[0]}-01-01 TO {ys[0]}-12-31])'
    # Default relevance order: sort=CITED desc returns the most cited record that the synonym
    # expansion matches, which for a drug topic is a trial of a different androgen drug.
    params = {'query': query, 'format': 'json', 'resultType': 'core',
              'pageSize': str(max(1, min(int(max_results or 5), 10)))}
    try:
        d = json.loads(http_text('https://www.ebi.ac.uk/europepmc/webservices/rest/search?' +
                                 urllib.parse.urlencode(params), timeout=20, attempts=1))
    except Exception:  # noqa: BLE001 (the caller reports no record)
        return []
    out: list[dict] = []
    for r in (d.get('resultList') or {}).get('result') or []:
        title = squash(re.sub(r'<[^>]+>', ' ', r.get('title') or ''))
        if not title:
            continue
        abstract = squash(re.sub(r'<[^>]+>', ' ', r.get('abstractText') or ''))
        journal = ((r.get('journalInfo') or {}).get('journal') or {}).get('title') or \
            r.get('journalTitle') or ''
        authors = [a.strip() for a in (r.get('authorString') or '').split(',') if a.strip()][:6]
        pmid = str(r.get('pmid') or '')
        pmcid = str(r.get('pmcid') or '')
        out.append({
            'pmid': pmid, 'title': title, 'journal': journal or r.get('journalTitle') or '',
            'year': str(r.get('pubYear') or ''), 'authors': authors, 'abstract': abstract,
            'kind': 'journal article', 'doi': r.get('doi') or '', 'pmcid': pmcid,
            'source': 'Europe PMC', 'open_access': r.get('isOpenAccess') == 'Y',
            'url': (f'https://europepmc.org/article/{r.get("source") or "MED"}/{r.get("id")}'
                    if r.get('id') else (f'https://pubmed.ncbi.nlm.nih.gov/{pmid}/' if pmid else '')),
        })
    return out
