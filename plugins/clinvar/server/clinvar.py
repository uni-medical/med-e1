# ClinVar: germline variant classifications.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

# ------------------------------------------------------------------ ClinVar
CLINVAR_DB = Path(os.environ.get('MEDREF_CLINVAR', 'clinvar.sqlite'))

CLINVAR_VERSION = 'variant_summary release as of 2026-11-23 (NCBI rebuilds it weekly)'

CLINVAR_LICENSE = 'public domain (U.S. Government work, NCBI/NLM)'

def clinvar(gene: str = '', variant: str = '', condition: str = '',
            significance: str = '', limit: int = 20) -> dict:
    """ClinVar: the submitters' classification of a variant, and the variants a gene is known for.

    A clinical genetics question can turn on a specific variant (is c.845G>A in HFE pathogenic?),
    or on which conditions a gene's pathogenic variants cause.  The off-line index is one row per
    GRCh38 variation, with the aggregate classification, its review status and the conditions.
    The classification is a submitted consensus, not a clinical report: the review status decides
    how much weight it carries, and a conflicting or single-submitter classification is not the
    same evidence as an expert-panel one.
    """
    gene = (gene or '').strip()
    variant = (variant or '').strip()
    condition = (condition or '').strip()
    significance = (significance or '').strip().lower()
    limit = max(1, min(int(limit or 20), 100))
    if not (gene or variant or condition):
        raise ValueError('give a gene (HGNC symbol, e.g. HFE), a variant (an HGVS c. or p. change, '
                         'e.g. c.845G>A), or a condition; ClinVar is a variant archive, not a general search')
    if not CLINVAR_DB.exists():
        raise ValueError('the ClinVar index is not available on this service (assets/clinvar.sqlite); '
                         'use search_medical_references/orphanet for the gene-disease relation instead')
    if condition and significance and ('benign' in significance or 'uncertain' in significance
                                       or 'vus' in significance or 'conflict' in significance):
        raise ValueError('conditions are stored for the pathogenic/likely-pathogenic rows only, so a '
                         'condition cannot be combined with a benign or uncertain filter; pass a gene '
                         'with that significance instead')
    con = sqlite3.connect(f'file:{CLINVAR_DB}?mode=ro', uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA query_only=ON')
    con.execute('PRAGMA cache_size=-8192')
    where, params = [], []
    if gene:
        where.append('upper(gene)=upper(?)')
        params.append(gene)
    if variant:
        # A session may send the coding change, the protein change, or both with punctuation.
        v = variant if '%' in variant else '%' + variant + '%'
        where.append('(hgvs LIKE ?)')
        params.append(v)
    if condition:
        where.append('conditions LIKE ?')
        params.append('%' + condition + '%')
    if significance:
        if 'pathogenic' in significance and 'benign' not in significance:
            where.append('pathogenic=1')
        elif 'benign' in significance:
            where.append('class_rank=3')
        elif 'uncertain' in significance or 'vus' in significance or 'conflict' in significance:
            where.append('class_rank=2')
    sql_where = (' WHERE ' + ' AND '.join(where)) if where else ''
    out = {'query': {'gene': gene, 'variant': variant, 'condition': condition,
                     'significance': significance},
           'source': 'ClinVar (NCBI)',
           'version': CLINVAR_VERSION, 'license': CLINVAR_LICENSE,
           'variants': [], 'conditions': [], 'genes': []}
    sig_sql = ''
    if significance:
        if 'pathogenic' in significance and 'benign' not in significance:
            sig_sql = ' AND pathogenic=1'
        elif 'benign' in significance:
            sig_sql = ' AND class_rank=3'
        elif 'uncertain' in significance or 'vus' in significance or 'conflict' in significance:
            sig_sql = ' AND class_rank=2'
    if gene and not variant and not condition:
        total = con.execute('SELECT count(*) FROM variants WHERE upper(gene)=upper(?)', (gene,)).fetchone()[0]
        counts = con.execute('SELECT class_rank, count(*) FROM variants WHERE upper(gene)=upper(?) '
                             'GROUP BY class_rank', (gene,)).fetchall()
        out['gene'] = gene
        out['variant_count'] = total
        out['classification_counts'] = {
            {0: 'pathogenic/likely pathogenic', 2: 'uncertain/conflicting', 3: 'benign/likely benign',
             4: 'other/not provided'}.get(r[0], 'other'): r[1] for r in counts}
        rows = con.execute('SELECT * FROM variants WHERE upper(gene)=upper(?)' + sig_sql +
                           ' ORDER BY class_rank ASC, review_rank ASC, evaluated_sort DESC LIMIT ?',
                           (gene, min(limit, 30))).fetchall()
        out['variants'] = [dict(r) for r in rows]
        conds = collections.Counter()
        for r in con.execute('SELECT conditions FROM variants WHERE upper(gene)=upper(?) '
                             'AND pathogenic=1 AND conditions<>"" LIMIT 500', (gene,)):
            for c in re.split(r'[|;]', r[0]):
                c = c.strip()
                if c and c.lower() not in ('not provided', 'not specified', 'see cases', 'not in db'):
                    conds[c] += 1
        out['conditions'] = [{'condition': c, 'variants': n} for c, n in conds.most_common(10)]
    elif variant:
        rows = con.execute('SELECT * FROM variants' + sql_where +
                           ' ORDER BY class_rank ASC, review_rank ASC, evaluated_sort DESC LIMIT ?',
                           (*params, limit)).fetchall()
        out['variants'] = [dict(r) for r in rows]
        out['variant_count'] = con.execute('SELECT count(*) FROM variants' + sql_where,
                                           tuple(params)).fetchone()[0]
    else:
        rows = con.execute('SELECT gene, count(*) AS n FROM variants' + sql_where +
                           ' AND pathogenic=1 GROUP BY gene ORDER BY n DESC LIMIT ?'
                           if sql_where else
                           'SELECT gene, count(*) AS n FROM variants WHERE pathogenic=1 '
                           'GROUP BY gene ORDER BY n DESC LIMIT ?',
                           (*params, limit)).fetchall()
        out['genes'] = [{'gene': r[0], 'pathogenic_variants': r[1]} for r in rows]
        rows = con.execute('SELECT * FROM variants' + sql_where +
                           ' ORDER BY class_rank ASC, review_rank ASC LIMIT ?',
                           (*params, min(limit, 30))).fetchall()
        out['variants'] = [dict(r) for r in rows]
    con.close()
    out['note'] = ('ClinVar holds submitters\' classifications, not a clinical diagnosis. Read the '
                   'review status: "reviewed by expert panel" or "practice guideline" is the strongest; '
                   '"criteria provided, single submitter" is one laboratory\'s view; "conflicting '
                   'classifications" means the submitters disagree, and a variant of uncertain '
                   'significance is not a diagnosis. Absence from ClinVar is not evidence of benignity.')
    return out
