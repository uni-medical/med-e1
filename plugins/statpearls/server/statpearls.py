# StatPearls chapters found in the index by title or content, for the literature search.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

def indexed_chapter(title: str) -> dict | None:
    """The indexed StatPearls chapter for a PubMed book-chapter title, when this release has it.

    PubMed returns the chapter's NBK accession but the LitArch nxml files carry no NBK, so the
    index's own document id is what get_reference reads.  A title match connects the two, and the
    session gets the full chapter from the local index instead of waiting on the archive.
    """
    t = squash(title or '')
    if len(t) < 4:
        return None
    # The index's `names` table holds the title folded the same way (`norm_name`): a curly
    # apostrophe, a ligature or an en dash in the source title then still matches the straight
    # form PubMed prints.  A LIKE on the raw title stays as the fallback for a title the names
    # table does not carry.
    key = norm_name(t)
    try:
        c = db()
        try:
            row = c.execute(
                "SELECT d.id, d.title, d.year FROM names n JOIN documents d ON d.id = n.doc_id "
                "WHERE n.norm = ? AND d.source='statpearls' LIMIT 1", (key,)).fetchone()
            if row:
                return {'id': row['id'], 'title': row['title'], 'year': row['year']}
            row = c.execute(
                "SELECT id, title, year FROM documents WHERE source='statpearls' "
                "AND lower(title)=lower(?) ORDER BY year DESC LIMIT 1", (t,)).fetchone()
            if row:
                return {'id': row['id'], 'title': row['title'], 'year': row['year']}
            row = c.execute(
                "SELECT id, title, year FROM documents WHERE source='statpearls' "
                "AND (lower(title) LIKE lower(?) OR lower(?) LIKE '%' || lower(title) || '%') "
                "ORDER BY length(title) DESC LIMIT 1", (t + '%', t)).fetchone()
            if row:
                return {'id': row['id'], 'title': row['title'], 'year': row['year']}
        finally:
            c.close()
    except sqlite3.Error:
        return None
    return None

def _indexed_statpearls(q: str, limit: int) -> list[dict]:
    """StatPearls chapters from the offline release for a query PubMed could not answer.

    The live Bookshelf path must not be the only route to a chapter: the LitArch release in the
    index has 9,654 chapters and its own full-text search.  A chapter found this way carries the
    index id, which get_reference reads at once.
    """
    try:
        c = db()
        try:
            res = search(c, q, 'statpearls', '', max(3, limit))
            arts = []
            for h in res.get('hits', [])[:limit]:
                arts.append({'kind': 'book chapter', 'book': 'StatPearls (NCBI Bookshelf)',
                             'title': h.get('title', ''), 'year': h.get('year', ''),
                             'indexed_chapter': h.get('id', ''),
                             'abstract': h.get('snippet', ''), 'url': h.get('url', '')})
            return arts
        finally:
            c.close()
    except sqlite3.Error:
        return []
