# pubmed_search: the literature search behind the tool (query broadening, ranking, books).
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

ARTICLE_TYPES = {
    'guideline': '(guideline[pt] OR "practice guideline"[pt] OR "consensus development conference"[pt] OR '
                 '"consensus development conference, nih"[pt])',
    'review': 'review[pt]',
    'systematic-review': '"systematic review"[pt]',
    'meta-analysis': 'meta-analysis[pt]',
    'rct': '"randomized controlled trial"[pt]',
}

def _pubmed_candidates(q: str, books_only: bool, article_type: str = '') -> list[tuple[str, str]]:
    """The query as asked, then progressively looser forms of it.

    PubMed ANDs a short query's terms; a six-word clinical question therefore returns nothing
    even when the literature has the answer.  A clinical query is usually "the condition" followed
    by the decision ("... first-line treatment", "... diagnostic criteria"), so the condition is
    the prefix before the first decision word: that prefix is tried first, then the shortest
    prefixes.  The caller's own query stays first, so a well-shaped query is answered exactly.
    A short books_only query is tried as an exact phrase before the unquoted form: StatPearls
    chapter titles name the subject, while PubMed's dictionary mapping of an unquoted phrase
    returns chapters that merely mention the words.
    """
    suffix = ' AND "statpearls"[book]' if books_only else ''
    if article_type and article_type in ARTICLE_TYPES and not books_only:
        suffix += ' AND (' + ARTICLE_TYPES[article_type] + ')'
    terms = _query_terms(q)
    out, seen = [], set()

    def add(label: str, part: list[str]) -> None:
        if len(part) < 2:
            return
        term = f'({" ".join(part)}){suffix}'
        if term not in seen:
            seen.add(term)
            out.append((label, term))

    if books_only:
        # A StatPearls chapter is titled for its subject ("Osteopathic Manipulative Treatment:
        # Muscle Energy Procedure - Lumbar Vertebrae").  PubMed's default mapping of an unquoted
        # three-word query ANDs loose dictionary forms ("muscle s", "energie", "methods") and the
        # relevance sort then returns a chapter that merely mentions the words.  The exact phrase
        # is tried first for a short query; a phrase no chapter carries returns nothing and the
        # unquoted search below runs unchanged, so this narrows nothing away.
        phrase = ' '.join(re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]*", q))
        if 2 <= len(terms) <= 4 and phrase and '"' not in q:
            quoted = f'("{phrase}"){suffix}'
            if quoted not in seen:
                seen.add(quoted)
                out.append(('as an exact phrase', quoted))
        out.append(('as asked', f'({q}){suffix}'))
        # A two-word book query whose qualifier no chapter carries ("ulceroglandular tularemia")
        # used to have no looser form at all: the exact phrase and the AND both returned nothing
        # while the chapter titled "Tularemia" sat in the index.  Try the subject term alone and
        # the OR of the terms, so a qualifier narrows the ranking instead of emptying the answer.
        if len(terms) >= 2:
            for t in terms[:3]:
                one = f'({t}){suffix}'
                if one not in seen:
                    seen.add(one)
                    out.append((f'the term "{t}"', one))
            or_term = f'({" OR ".join(terms[:6])}){suffix}'
            if or_term not in seen:
                seen.add(or_term)
                out.append(('any of the terms', or_term))
    else:
        out.append(('as asked', f'({q}){suffix}' if suffix else q))
        seen.add(out[-1][1])
    if len(terms) > 2:
        cut = next((i for i, t in enumerate(terms) if t in DECISION_WORDS and i >= 2), None)
        if cut is not None:
            add(f'the condition, before "{terms[cut]}"', terms[:cut])
        add('the first 3 terms', terms[:3])
        add('the first 4 terms', terms[:4])
        # A long question cut to its first two terms is no longer its subject: a query naming an
        # author and a subject becomes the author's name alone and finds an unrelated paper.  The
        # two-term form is only a narrowing for a question that is already short.
        if len(terms) <= 4:
            add('the first 2 terms', terms[:2])
        or_term = f'({" OR ".join(terms[:6])}){suffix}'
        if or_term not in seen:
            seen.add(or_term)
            out.append(('any of the terms', or_term))
    return out

def pubmed(query: str, max_results: int = 5, years: str = '', full_text: bool = False,
           books_only: bool = False, article_type: str = '') -> dict:
    q = (query or '').strip()
    if not q:
        raise ValueError('give a PubMed query')
    article_type = (article_type or '').strip().lower().replace('_', '-').replace(' ', '-')
    if article_type and article_type not in ARTICLE_TYPES:
        raise ValueError(f'unknown article_type `{article_type}`; use one of: {", ".join(ARTICLE_TYPES)}, or omit it')
    if article_type and books_only:
        raise ValueError('books_only and article_type cannot be combined; a book chapter is not a journal article type')
    max_results = max(1, min(int(max_results or 5), 10))
    candidates = _pubmed_candidates(q, books_only, article_type)
    ids, used, how = [], q, 'as asked'
    qterms = _query_terms(q)
    out = []
    fetch_failed = False
    # A looser form of a long question can find a record that only shares one common word with
    # it: a long systems-of-care question can be answered with a paper about an unrelated test,
    # and an author-plus-subject query with an unrelated paper.  For a question of four or more
    # terms, a broadened form is kept only when at least two of the question's own terms are in
    # the record; otherwise the next, less-drastic form is tried and the answer is reported as a
    # miss rather than as a misleading hit.
    for how, term in candidates:
        # A textbook chapter's relevance order is poor, and a chapter titled for the topic can sit
        # just below one that only mentions it; fetch a few more and rank them locally below.
        want = min(10, max(3, max_results * 2)) if books_only else max_results
        ids = _esearch_ids(term, years, want)
        if not ids:
            continue
        try:
            out = _fetch_records(ids)
        except Exception:  # noqa: BLE001 (Europe PMC may still answer)
            out = []
        if not out:
            fetch_failed = True
            continue
        if how != 'as asked' and not books_only and len(qterms) >= 4 and \
                not any(_record_matches(a, qterms, 2) for a in out):
            ids, out = [], []
            continue
        fetch_failed = False
        used = term
        break
    epmc_used = False
    indexed_used = False
    if not out:
        # PubMed's E-utilities have no record under any broadening of this query.  For a book
        # query the offline StatPearls release is the same source and is searchable by content,
        # so read it before telling the session the textbook is silent; for an article query ask
        # Europe PMC, which mirrors PubMed and adds preprints, Agricola and open full texts.
        if books_only:
            out = _indexed_statpearls(q, max_results) if '_indexed_statpearls' in globals() else []
        else:
            out = (_europepmc_search(q, years, max_results, article_type)
                   if '_europepmc_search' in globals() else [])
        if out and books_only:
            indexed_used = True
            used, how = q, 'the offline StatPearls index'
        elif out:
            epmc_used = True
            used, how = q, 'Europe PMC'
        else:
            return {'query': q, 'query_used': '', 'broadened': len(candidates) > 1, 'count': 0,
                    'articles': [], 'source': 'PubMed (NLM) and Europe PMC',
                    'retrieved': datetime.now(timezone.utc).strftime('%Y-%m-%d'),
                    'note': ('no record for this query in PubMed (nor in its broadened forms) or '
                             'Europe PMC; ' if len(candidates) > 1 else
                             'no record for this query in PubMed or Europe PMC; ')
                            + 'try a different wording (2-4 clinical terms)'
                            + (' or drop books_only' if books_only else '')}
    for a in out:
        if a.get('kind') == 'book chapter' and 'statpearls' in (a.get('book') or '').lower():
            hit = indexed_chapter(a.get('title') or '') if 'indexed_chapter' in globals() else None
            if hit:
                a['indexed_chapter'] = hit['id']
    if books_only and len(out) > 1:
        # A StatPearls chapter is titled for its subject, so the chapter whose title carries the
        # query's terms is the one about the topic; PubMed's relevance sort can put a chapter that
        # merely mentions the words first (a sign or a synonym).  PubMed's order is kept among ties.
        qterms = _query_terms(q)
        out.sort(key=lambda rec: (
            sum(1 for t in qterms if t in (rec.get('title') or '').lower()),
            sum(1 for t in qterms if t in (rec.get('abstract') or '').lower())), reverse=True)
        out = out[:max_results]
    # The article-type filter is not part of the topic: never let its words ("guideline",
    # "practice", "consensus") select the full-text passages.
    # The filter words ("statpearls", "book", "guideline") are not part of the topic; select the
    # chapter passage by the session's own query terms.
    terms = _query_terms(q) if (article_type or books_only) else (_query_terms(used) or _query_terms(q))
    # The OR fallback can return a record that merely shares one common word with the question.
    # Keep only records that carry at least two of the question's terms; a fallback that only
    # found noise is reported as no result rather than as a misleading hit.
    if how.startswith('any of the terms'):
        want = min(2, len(_query_terms(q)))
        out = [a for a in out if _record_matches(a, _query_terms(q), want)]
    if not out:
        return {'query': q, 'query_used': used if how != 'as asked' else '', 'how': how,
                'broadened': how != 'as asked',
                'count': 0, 'articles': [], 'source': 'PubMed (NLM)',
                'retrieved': datetime.now(timezone.utc).strftime('%Y-%m-%d'),
                'note': (f'the broadened search {used!r} matched only records that do not carry the '
                         f'topic; try a different wording (2-4 clinical terms)')
                        if how != 'as asked' else 'no PubMed record for this query'}
    if full_text:
        fetched = 0
        for a in out:
            if fetched >= 4:
                break
            if not a.get('pmcid'):
                continue
            try:
                ft = _pmc_full_text(a['pmcid'], terms)
            except Exception:
                ft = None
            if ft and ft.get('passages'):
                a['full_text'] = ft['passages']
                a['full_text_url'] = ft['url']
                a['full_text_license'] = ft.get('license', '')
                a['full_text_matched'] = bool(ft.get('matched'))
                a['full_text_origin'] = ft.get('origin', 'PubMed Central')
                fetched += 1
    note = ('abstracts; set full_text=true to read the matching passages of open-access PubMed Central '
            'articles; book chapters (e.g. StatPearls on NCBI Bookshelf) are included')
    if epmc_used:
        note = (('PubMed found records but did not return them (a server error); the same query was '
                 'answered by Europe PMC (which mirrors PubMed and adds preprints and open full texts). '
                 if fetch_failed else
                 'PubMed returned no record for any form of this query; the same query was searched in '
                 'Europe PMC (which mirrors PubMed and adds preprints and open full texts). ') + note)
    elif indexed_used:
        note = ('PubMed returned no record for any form of this query; the same topic was searched in '
                'the offline StatPearls release (source=statpearls), whose chapters are read at once '
                'with get_reference by their `indexed full chapter` id. ' + note)
    elif how not in ('as asked', 'as an exact phrase'):
        note = (f'the query as asked returned nothing; PubMed was searched with {used!r} '
                f'({how}) instead. ' + note)
    chapter_read = []
    if books_only:
        # An abstract rarely states the decision sequence; the top chapter's matching passage
        # does, so a session that searches the textbook gets the text it would otherwise have
        # to ask for again.  Only the first chapter is read: the call stays fast, and the
        # session can read any other with get_reference NBK...
        for a in out[:1]:
            nbk = a.get('nbk') or ''
            if not nbk:
                continue
            try:
                # The passage is a bonus, not the search: use a chapter already read and cached
                # and never make the search wait on the archive.  get_reference is where the
                # session reads the whole chapter.
                ch = bookshelf.cached(nbk)
            except Exception:  # noqa: BLE001 (the abstract is still worth returning)
                ch = None
            if not ch:
                continue
            ps = bookshelf.passage(ch, terms)
            if ps:
                a['chapter_passage'] = ps
                a['chapter_updated'] = ch.get('updated', '')
                a['chapter_capture'] = ch.get('capture_date', '')
                a['chapter_url'] = ch.get('url', '')
                a['chapter_license'] = ch.get('license', '')
                chapter_read.append(nbk)
        if chapter_read:
            note += ('; the matching passages of the full chapter are included for '
                     + ', '.join(chapter_read) + ' (CC BY 4.0, read from the archived NCBI Bookshelf page)')
        else:
            note += ('; call get_reference with the chapter\'s NBK id (or its indexed_chapter id when '
                     'shown) to read its full text (treatment, evaluation, differential), not only the abstract')
        note += ('; books_only limits the search to StatPearls chapters and ranks the chapter whose '
                 'title carries the query first')
    if article_type:
        note += f'; the search was limited to PubMed article type {article_type}'
    return {'query': q, 'query_used': used, 'how': how,
            'broadened': how not in ('as asked', 'as an exact phrase', 'Europe PMC'), 'count': len(out),
            'literature_source': ('Europe PMC' if epmc_used else
                                  ('StatPearls (offline index)' if indexed_used else 'PubMed')),
            'article_type': article_type,
            'articles': out, 'source': ('Europe PMC (open bibliographic index)' if epmc_used else
                                        ('StatPearls [Internet] (offline NCBI LitArch release)' if indexed_used
                                         else 'PubMed (U.S. National Library of Medicine)')),
            'retrieved': datetime.now(timezone.utc).strftime('%Y-%m-%d'), 'note': note}


def _route_pubmed(c, body):
    return pubmed(body.get('query', ''), body.get('max_results', 5), body.get('years', ''),
                  bool(body.get('full_text', False)), bool(body.get('books_only', False)),
                  body.get('article_type', ''))


ROUTE_HANDLERS['/pubmed'] = _route_pubmed
