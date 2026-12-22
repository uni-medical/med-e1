# drug_profile: what the drug sources say about a drug, safety first.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations

FOCUS = {
    'indications': ('indication', 'indications', 'purpose', 'uses', 'indications and usage'),
    'dosage': ('dosage', 'dose', 'administration', 'how to use', 'directions'),
    'contraindications': ('contraindication', 'do not use', 'who should not'),
    'warnings': ('warning', 'boxed', 'precaution', 'safety'),
    'interactions': ('interaction', 'drug interaction'),
    'adverse': ('adverse', 'side effect', 'reaction'),
    'pregnancy': ('pregnancy', 'lactation', 'nursing', 'fertility'),
    'pharmacology': ('mechanism', 'pharmacodynamic', 'pharmacokinetic', 'absorption', 'metabolism', 'half-life',
                     'protein binding', 'toxicity', 'clearance', 'target', 'enzyme', 'transporter'),
    'class': ('categor', 'atc', 'drug group', 'class'),
    'all': (),
}

# A focus that asks for a section a label states and a pharmacology monograph may not.  For one
# of these, a document without the section is left out rather than filled with its description
# and mechanism: the answer to "does it have a contraindication" is not "here is how it works".
LABEL_FOCUS = frozenset(('contraindications', 'warnings', 'interactions', 'pregnancy', 'adverse',
                         'dosage'))

def label_terms(name: str, rx: dict | None) -> list[str]:
    """The names to ask the FDA label for: the typed name, then the RxNorm ingredients.

    A non-U.S. synonym or a brand is what a session types; the label is filed under the U.S.
    ingredient.  diclofenamide (a synonym) shares its RxCUI with dichlorphenamide (the ingredient),
    and a combination product's label is filed under "artemether and lumefantrine", not under the
    slash form.  Without this, drug_profile found no label and returned the monograph alone.
    """
    out = [name]
    # The FDA files a combination label in one order only ("sulfamethoxazole and trimethoprim",
    # "emtricitabine and tenofovir disoproxil"), and a session may type either order.  Both forms
    # are asked for: a reversed combination ("tenofovir disoproxil and emtricitabine") finds no
    # label while the canonical order does.
    if ' and ' in name.lower():
        parts = [p.strip() for p in re.split(r'(?i)\s+and\s+', name) if p.strip()]
        if len(parts) > 1:
            rev = ' and '.join(reversed(parts))
            if rev.lower() not in [x.lower() for x in out]:
                out.append(rev)
    ings: list[str] = []
    if rx:
        for m in rx.get('matches', []):
            for t in m.get('ingredients') or []:
                if t and t.lower() not in [x.lower() for x in ings]:
                    ings.append(t)
        for t in ings:
            if t.lower() not in [x.lower() for x in out]:
                out.append(t)
        if len(ings) > 1:
            joined = ' and '.join(ings[:3])
            if joined.lower() not in [x.lower() for x in out]:
                out.append(joined)
            reversed_joined = ' and '.join(reversed(ings[:3]))
            if reversed_joined.lower() not in [x.lower() for x in out]:
                out.append(reversed_joined)
        for m in rx.get('matches', []):
            n = m.get('name') or ''
            if not n:
                continue
            if n.lower() not in [x.lower() for x in out]:
                out.append(n)
            # A combination's RxNorm name is "artemether / lumefantrine"; openFDA files its
            # label under "artemether and lumefantrine".
            if m.get('tty') == 'MIN' or '/' in n:
                spelled = ' and '.join(x.strip() for x in n.split('/') if x.strip())
                if spelled and spelled.lower() not in [x.lower() for x in out]:
                    out.append(spelled)
    return out[:10]

def drug_profile(c: sqlite3.Connection, name: str, focus: str = '', max_chars: int = 9000) -> dict:
    norm = norm_name(name)
    if not norm:
        raise ValueError('give a drug name')
    rx = rx_lookup(name) if 'rx_lookup' in globals() else None
    # Search the index for the name as typed and for RxNorm's ingredients and synonyms, so a
    # brand name ("Zocor"), a synonym or a combination product still finds its entry.  The
    # ingredients come first: a brand family fills the term list with product names otherwise.
    terms = [name]
    if rx:
        for m in rx.get('matches', []):
            for t in m['ingredients']:
                if t and t.lower() not in [x.lower() for x in terms]:
                    terms.append(t)
        for m in rx.get('matches', []):
            if m['name'] and m['name'].lower() not in [x.lower() for x in terms]:
                terms.append(m['name'])
    ids: list[str] = []
    for term in terms[:8]:
        t = norm_name(term)
        if not t:
            continue
        for sql, args in [
            ('SELECT doc_id FROM names WHERE norm=?', (t,)),
            ('SELECT doc_id FROM names WHERE norm LIKE ? ORDER BY length(norm) LIMIT 12', (t + '%',)),
            ('SELECT doc_id FROM names WHERE norm LIKE ? LIMIT 12', ('%' + t + '%',)),
        ]:
            for r in c.execute(sql, args):
                if r['doc_id'] not in ids:
                    ids.append(r['doc_id'])
    if not ids:
        # The full-text fallback is for a name the `names` table does not carry (a spelling
        # variant, a brand).  A document whose *text* mentions the query is not a document about
        # it: search ranked the itraconazole label first for "artemether and lumefantrine"
        # because its interaction table lists artemether-lumefantrine, and drug_profile returned
        # that unrelated label as the drug's profile.  Keep a fallback hit only when the query's
        # own distinguishing word is in the document's name, so the live-FDA step below can still
        # find the right label.
        form_words = {'transdermal', 'tablets', 'tablet', 'capsule', 'capsules', 'injection',
                      'solution', 'suspension', 'ointment', 'extended', 'release', 'oral',
                      'topical', 'ophthalmic', 'intravenous', 'iv', 'im'}
        qtoks = [t for t in norm_name(name).split()
                 if len(t) >= 5 and t not in form_words]
        # A combination must be the document's own combination: the emtricitabine label carries
        # one of "tenofovir disoproxil and emtricitabine"'s words, but its name is the combination
        # that has both.  A single-drug query only needs its own word.
        needs_all = len([p for p in re.split(r'(?i)\s+and\s+', name) if p.strip()]) > 1
        hits = search(c, name, kind='drug', limit=6)['hits']
        hits += search(c, name, kind='drug_label', limit=6)['hits']
        for h in hits:
            if h['id'] in ids:
                continue
            row = c.execute('SELECT title, subtitle FROM documents WHERE id=?', (h['id'],)).fetchone()
            blob = norm_name(' '.join([(row['title'] or ''), (row['subtitle'] or '')])) if row else ''
            for r in c.execute('SELECT norm FROM names WHERE doc_id=? LIMIT 40', (h['id'],)):
                blob += ' ' + (r['norm'] or '')
            if qtoks and (not all(t in blob for t in qtoks) if needs_all
                          else not any(t in blob for t in qtoks)):
                continue
            ids.append(h['id'])
    focus = (focus or '').strip().lower()
    keys = FOCUS.get(focus, FOCUS['all'])
    meta = sources(c)
    # max_chars is the whole answer's budget, not each document's: with a per-document budget a
    # 9000-character answer comes back at 20,000, and a session that asks for 4000 sees its
    # context filled by the DrugBank monograph before the FDA label's safety sections.
    budget = max(1500, min(int(max_chars or 9000), 30000))
    safety_focus = focus in LABEL_FOCUS
    docs: list[dict] = []
    found_drug = False
    seen_source: set[str] = set()
    for did in ids:
        d = c.execute('SELECT * FROM documents WHERE id=?', (did,)).fetchone()
        if not d or d['kind'] not in ('drug', 'drug_label'):
            continue
        found_drug = True
        # one document per source: the exact drug and its label are both useful
        if d['source'] in seen_source:
            continue
        seen_source.add(d['source'])
        rows = c.execute('SELECT heading, text FROM sections WHERE doc_id=? ORDER BY ordinal', (did,)).fetchall()
        if keys:
            focused = [r for r in rows if any(k in (r['heading'] or '').lower() for k in keys)]
            if focused:
                rows = focused
            elif focus == 'class' or safety_focus:
                # neither a label nor a pharmacology monograph has this section for this drug;
                # do not answer a contraindication question with the drug's description.
                rows = []
            else:
                # a label-only focus (a mechanism a label does not state) falls back to the
                # monograph's core pharmacology
                rows = [r for r in rows if any(k in (r['heading'] or '').lower() for k in
                                               ('indication', 'mechanism', 'description', 'toxicity', 'pharmacology'))]
        if not rows:
            continue
        src = meta.get(d['source'], {})
        docs.append({'id': d['id'], 'title': d['title'], 'subtitle': d['subtitle'] or '',
                     'source': d['source'], 'source_label': src.get('label', d['source']),
                     'year': d['year'] or '', 'license': src.get('license', ''), 'url': d['url'] or '',
                     'sections': [{'heading': r['heading'], 'text': r['text']} for r in rows]})
        if len(docs) >= 2:
            break
    if not docs and not found_drug:
        # No DrugBank monograph and no FDA label.  For a vitamin, mineral, botanical or other
        # supplement the NIH ODS fact sheet is the authoritative source; the live openFDA label
        # would otherwise return an unrelated product that merely lists the name (ashwagandha
        # matches a homeopathic adrenal spray).
        ods = ods_document(c, ids, name, budget) if 'ods_document' in globals() else None
        if ods:
            return {'query': name, 'focus': focus or 'all', 'documents': [ods],
                    'note': 'No DrugBank monograph and no FDA label matches this name. The document '
                            'above is the NIH Office of Dietary Supplements fact sheet for it — the '
                            'U.S. government source for a vitamin, mineral, botanical or other '
                            'supplement, with its own Updated date. It is not a prescribing '
                            'monograph: read the Efficacy and Safety sections, treat the amounts as '
                            'dietary reference intakes rather than prescriptions, and check a '
                            'medicine interaction with utd_check_interactions.'}
    # The FDA label is filed under the U.S. ingredient, not always under the name the caller
    # used: ask it for the typed name, the RxNorm ingredient and a combination's "A and B" form.
    if not any(d['source'] == 'dailymed' for d in docs):
        for term in label_terms(name, rx):
            live = openfda_label(term, focus, budget=budget) if 'openfda_label' in globals() else None
            if live:
                docs.append(live)
                break
    rx_doc = rx_document(rx) if 'rx_document' in globals() else None
    if rx_doc:
        docs.insert(0, rx_doc)
    if not docs:
        # A person may name a product that has no DrugBank entry and no label: a supplement, a
        # foreign brand, a compounded or tainted product.  The FDA enforcement record is then the
        # fact that identifies it, instead of a bare error.
        enf = enforcement_document(name, budget=budget) if 'enforcement_document' in globals() else None
        if enf:
            return {'query': name, 'focus': focus or 'all', 'documents': [enf],
                    'note': 'No DrugBank monograph and no FDA label matches this name; the document '
                            'above is the FDA enforcement record for it (a recall, market withdrawal '
                            'or safety alert). It identifies the product and what the FDA found; it is '
                            'not a prescribing monograph, so state no dose, indication or interaction '
                            'from it. Check the record\'s classification and date before relying on it.'}
        if found_drug:
            return {'query': name, 'focus': focus or 'all',
                    'documents': [rx_doc] if rx_doc else [],
                    'note': f'The sources held for `{name}` do not state its {focus or "requested section"}; '
                            'the monograph has no such section and no FDA label for it was found. '
                            'Do not infer it from the drug\'s description or mechanism; say the source '
                            'does not state it and check another source (the prescriber\'s information '
                            'or the product label).'}
        sug = rx_suggest(name) if 'rx_suggest' in globals() else []
        note = (f'No DrugBank document, NIH ODS supplement fact sheet, FDA label or FDA enforcement record '
                f'matches `{name}`. '
                + ('The closest RxNorm names are listed above; pass one of them to read its profile. '
                   if sug else 'Check the spelling or try the generic or ingredient name. ')
                + 'If the product is a supplement, a herbal product or a foreign brand with no '
                  'source, say that the environment holds no entry for it — do not describe '
                  'it from memory.')
        return {'query': name, 'focus': focus or 'all', 'documents': [], 'suggestions': sug,
                'note': note}
    # Answer order: identity, then the FDA label, then the pharmacology monograph.  A clinician
    # checks the contraindication, warning and interaction before the mechanism, and with a
    # small max_chars the old order let the monograph's description fill the budget first.
    rank = {'rxnorm': 0, 'dailymed': 1, 'openfda': 1, 'drugbank': 2}
    docs.sort(key=lambda d: rank.get(d['source'], 3))
    # Within a label, read the safety sections first when no focus was asked: the label states
    # dose and indications at length, and a session that stops at the truncated end must still
    # have seen the contraindication.
    if not keys:
        order = ('boxed', 'contraindication', 'warning', 'interaction', 'adverse', 'pregnancy',
                 'specific populations', 'overdosage', 'dosage', 'indication')
        for d in docs:
            if d['source'] in ('dailymed', 'openfda'):
                d['sections'].sort(key=lambda s: next(
                    (i for i, w in enumerate(order) if w in (s['heading'] or '').lower()), len(order)))
    # Give each document a share of the one budget; a body section that does not fit says so
    # rather than being cut silently at the end of the answer.
    rx_share = min(900, max(300, budget // 10)) if len(docs) > 1 else budget
    others = max(1, len(docs) - 1)
    share = max(600, (budget - rx_share) // others)
    kept = []
    for i, d in enumerate(docs):
        limit = rx_share if (i == 0 and d['source'] == 'rxnorm') else share
        out, used = [], 0
        for s in d['sections']:
            t = s['text'] or ''
            if used >= limit:
                break
            room = limit - used
            cut = len(t) > room
            if cut:
                t = t[:room]
            if t:
                if cut:
                    t += (' … [truncated here; ask focus=<section> or a larger max_chars for the '
                          'rest of this section]')
                out.append({'heading': s['heading'], 'text': t})
                used += len(t)
        d['sections'] = out
        if out:
            kept.append(d)
    docs = kept
    note = ('RxNorm is the name/ingredient vocabulary; DrugBank is pharmacology; a DailyMed label '
            'or the live openFDA label is the FDA label; an NIH ODS fact sheet is the source for '
            'a supplement no monograph holds. Check interactions, doses and '
            'contraindications against the monograph and the label when they decide the question.')
    if safety_focus and not any(any(k in (s['heading'] or '').lower() for k in keys)
                                for d in docs for s in d['sections']):
        note = (f'No source held for `{name}` states its {focus}; do not infer it from the other '
                'sections. ' + note)
    return {'query': name, 'focus': focus or 'all', 'documents': docs, 'note': note}


def _route_drug(c, body):
    return drug_profile(c, body.get('name', ''), body.get('focus', ''), body.get('max_chars', 9000))


ROUTE_HANDLERS['/drug'] = _route_drug
