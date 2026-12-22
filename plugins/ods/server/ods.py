# NIH Office of Dietary Supplements fact sheets for supplements.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

def ods_document(c: sqlite3.Connection, ids: list[str], name: str, budget: int) -> dict | None:
    """The NIH ODS fact sheet for a supplement, when no drug monograph or label holds the name.

    The ODS fact sheets are the authoritative U.S. government source for vitamins, minerals,
    botanicals and other supplements, which RxNorm, DrugBank and the FDA labels do not cover.
    The health-professional page is preferred over the consumer page (its id is the longer one);
    a section's own heading is returned so the caller can read Efficacy or Safety directly.
    """
    row = None
    for did in ids:
        d = c.execute('SELECT * FROM documents WHERE id=?', (did,)).fetchone()
        if d and d['source'] == 'ods':
            row = d
            break
    if row is None:
        t = norm_name(name)
        if t:
            row = c.execute(
                "SELECT d.* FROM names n JOIN documents d ON d.id=n.doc_id "
                "WHERE n.norm=? AND d.source='ods' ORDER BY length(d.id) DESC LIMIT 1", (t,)).fetchone()
    if row is None:
        return None
    rows = c.execute('SELECT heading, text FROM sections WHERE doc_id=? ORDER BY ordinal',
                     (row['id'],)).fetchall()
    out, total = [], 0
    for r in rows:
        t = r['text']
        if total + len(t) > budget:
            t = t[:max(0, budget - total)]
        if not t:
            break
        out.append({'heading': r['heading'], 'text': t})
        total += len(t)
        if total >= budget:
            break
    if not out:
        return None
    src = sources(c).get('ods', {})
    return {'id': row['id'], 'title': row['title'], 'subtitle': row['subtitle'] or '',
            'source': 'ods', 'source_label': src.get('label', 'NIH Office of Dietary Supplements'),
            'year': row['year'] or '', 'license': src.get('license', ''), 'url': row['url'] or '',
            'sections': out}
