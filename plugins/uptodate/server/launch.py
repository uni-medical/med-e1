#!/usr/bin/env python3
"""Start the UpToDate MCP server with the cluster's service name accepted and four repairs.

The server's Streamable-HTTP transport enables DNS-rebinding protection by default and then
rejects a Host header that is not localhost; a session reaches it by the container name
`uptodate_api:8000`, which the default rejects with HTTP 421.  This is an internal, read-only
service on the cluster network, so the protection is disabled here and the rest of the server is
started unchanged.

The repairs are in this plugin, not in the UpToDate server image.  They only change how an input
the model actually sends is answered, never the snapshot's text:

* The server's `initialize` instructions named the tools `utd_search`, `utd_read`, ...; a session
  sees them as `mcp__utd__utd_search`, and a call to the bare name is an unknown tool.  The
  instruction text is replaced with one that names the tools as the session does (in
  `mcp_instructions.py`, applied to the worker processes by `mcp_launch.py`).  The server's
  prompt text is not the snapshot.
* `utd_read` with a section name that is not a heading (or one that matches several headings)
  used to return an error object.  A session then either guessed anchors or left the topic.  The
  wrapper below searches the topic's own section index for the filter's words and returns the
  best-matching passage(s) as normal text with a note; when the topic truly has no such words it
  returns the outline (so the next call can use an anchor) instead of an error.  It also accepts a
  topic and a graphic id together, and clamps `max_chars` instead of rejecting a large value.
* A successful section read also carries a map of its topic (`data.nearby_sections`): the topic's
  top-level headings and the read section's siblings at each level, with anchors.  A section read
  shows only its own text, so without the map a sibling section that carries the decision is
  invisible (a read of topic 2029's "Vertebral imaging" section does not show the "Bone mineral
  density" section beside it).  The map adds names and anchors only.
* `utd_drug` with a name that carries a route or dosage form ("scopolamine transdermal") is
  retried with that form word stripped, and a name still not found is answered with the nearest
  monographs instead of a bare error.
* `utd_calculator`'s `describe` now gives each radio option its own label when the server's page
  parser took the whole group's text for every option (a yes/no group's enum was
  "No (0) Yes (1)" twice), and `run` accepts a choice field as its word, boolean or point value
  and treats a null input as absent.
* `utd_calculator`'s `search` now falls back to the titles that carry the most of a query's content
  words when the server's own all-words substring test finds nothing, so a clinical query
  ("pretest probability coronary artery disease obstructive") reaches the calculator whose title
  carries "coronary artery disease" instead of returning `results: []`.
"""
import os
import re
import sys

sys.path.insert(0, '/app')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import anyio  # noqa: E402
from mcp.server.transport_security import TransportSecuritySettings  # noqa: E402

import utd_clinical.core as core  # noqa: E402
import utd_clinical.server as server  # noqa: E402
import utd_clinical.topics as topics  # noqa: E402

import mcp_instructions  # noqa: E402

server.mcp.settings.transport_security = TransportSecuritySettings(
    enable_dns_rebinding_protection=False,
)

# ----------------------------------------------------------------- drug name forms
# The server's resolver strips dose and many form words but not the routes that a model often
# appends ("transdermal", "topical", "ophthalmic", ...).  Adding them here means the existing
# variant logic ("scopolamine transdermal" -> "scopolamine") does the rest.
_FORM_EXTRA = (r'transdermal|transderm|topical|ophthalmic|otic|nasal|rectal|vaginal|buccal|'
               r'sublingual|parenteral|intravenous|intramuscular|subcutaneous|td')
try:
    core._FORM_WORD_RE = re.compile(core._FORM_WORD_RE.pattern + '|' + _FORM_EXTRA, re.I)
except Exception:  # noqa: BLE001 - a changed utd_clinical module must not stop the service
    pass

_orig_drug_profile = server.drug_profile


def _drug_profile(drug, *args, **kwargs):
    res = _orig_drug_profile(drug, *args, **kwargs)
    if res.get('ok') is not False:
        return res
    if (res.get('error') or {}).get('code') != 'DRUG_NOT_FOUND':
        return res
    # Retry with the trailing words removed ("scopolamine transdermal" -> "scopolamine"),
    # longest first, so a real two-word name is still tried whole.
    toks = str(drug or '').split()
    for n in range(len(toks) - 1, 0, -1):
        alt = ' '.join(toks[:n])
        r = _orig_drug_profile(alt, *args, **kwargs)
        if r.get('ok') is not False:
            r.setdefault('warnings', []).append(
                f'read the monograph for {alt!r}; the requested name {drug!r} included a route '
                f'or dosage-form word')
            return r
    try:
        near = core.resolve_drug(str(drug), kwargs.get('population', 'adult'))
    except Exception:  # noqa: BLE001
        near = {}
    cands = near.get('candidates') or near.get('suggestions') or []
    if cands:
        res.setdefault('error', {})['suggestions'] = cands[:8]
        res['error']['message'] += ('; the closest monograph names are in suggestions, pass one '
                                    'of them as drug')
    return res


server.drug_profile = _drug_profile

# ----------------------------------------------------------------- drug arguments
# A session sends the section name it knows, not the schema's exact word: "indication",
# "adverse_effects", "renal_adjustment", "side effects".  The server's tool declares a Literal
# list, so pydantic rejects the whole call before any repair can run (a session that sends
# "indication" can repeat it and never get a monograph).  The tool is re-registered below with a
# plain string list; these names are mapped to the page's sections first and an unrecognised one
# is dropped with a warning instead of losing the call.
_SECTION_ALIASES = {
    'dosing': 'dosing', 'dose': 'dosing', 'dosage': 'dosing', 'dosages': 'dosing',
    'adult_dosing': 'dosing', 'adult': 'dosing',
    'pediatric_dosing': 'pediatric_dosing', 'pediatric': 'pediatric_dosing',
    'paediatric': 'pediatric_dosing', 'paediatric_dosing': 'pediatric_dosing',
    'pediatrics': 'pediatric_dosing', 'child': 'pediatric_dosing',
    'renal': 'renal', 'renal_adjustment': 'renal', 'renal_dosing': 'renal',
    'renal_impairment': 'renal', 'kidney': 'renal', 'kidney_dosing': 'renal',
    'hepatic': 'hepatic', 'hepatic_adjustment': 'hepatic', 'hepatic_dosing': 'hepatic',
    'hepatic_impairment': 'hepatic', 'liver': 'hepatic',
    'older_adult': 'older_adult', 'older_adults': 'older_adult', 'geriatric': 'older_adult',
    'elderly': 'older_adult', 'geriatrics': 'older_adult',
    'interactions': 'interactions', 'interaction': 'interactions',
    'drug_interactions': 'interactions', 'drug_interaction': 'interactions',
    'contraindications': 'contraindications', 'contraindication': 'contraindications',
    'contraindicated': 'contraindications',
    'warnings': 'warnings', 'warning': 'warnings', 'precautions': 'warnings',
    'precaution': 'warnings', 'cautions': 'warnings',
    'boxed_warning': 'boxed_warning', 'boxed_warnings': 'boxed_warning',
    'black_box': 'boxed_warning', 'black_box_warning': 'boxed_warning', 'boxed': 'boxed_warning',
    'pregnancy': 'pregnancy', 'pregnancy_lactation': ('pregnancy', 'lactation'),
    'pregnancy_and_lactation': ('pregnancy', 'lactation'), 'preg_lactation': ('pregnancy', 'lactation'),
    'lactation': 'lactation', 'breastfeeding': 'lactation', 'breast_feeding': 'lactation',
    'indications': 'indications', 'indication': 'indications', 'use': 'indications',
    'uses': 'indications', 'labeled_indications': 'indications',
    'brand_names': 'brand_names', 'brand_name': 'brand_names', 'brands': 'brand_names',
    'brand': 'brand_names', 'trade_names': 'brand_names', 'trade_name': 'brand_names',
    'adverse': 'adverse', 'adverse_effects': 'adverse', 'adverse_effect': 'adverse',
    'adverse_events': 'adverse', 'adverse_event': 'adverse', 'adverse_reactions': 'adverse',
    'adverse_reaction': 'adverse', 'side_effects': 'adverse', 'side_effect': 'adverse',
    'sideeffect': 'adverse', 'toxicity': 'adverse',
}
_VALID_SECTIONS = {
    'dosing', 'pediatric_dosing', 'renal', 'hepatic', 'older_adult', 'interactions',
    'contraindications', 'warnings', 'boxed_warning', 'pregnancy', 'lactation',
    'indications', 'brand_names', 'adverse',
}


def _split_sections(sections):
    """The accepted section names in a model's input, plus the words that are not sections."""
    if sections is None:
        return None, []
    if isinstance(sections, str):
        sections = [sections]
    out, bad = [], []
    for raw in sections:
        for part in re.split(r'[,;/]|\band\b', str(raw)):
            key = re.sub(r'[^a-z0-9]+', '_', part.strip().lower()).strip('_')
            if not key:
                continue
            mapped = _SECTION_ALIASES.get(key, key if key in _VALID_SECTIONS else None)
            if mapped is None:
                bad.append(part.strip())
                continue
            for name in ((mapped,) if isinstance(mapped, str) else mapped):
                if name not in out:
                    out.append(name)
    return (out or None), bad


_prev_drug_profile = server.drug_profile


def _drug_profile_repair(drug, population='adult', sections=None, indication=None,
                         patient=None, include_blocks=False):
    secs, bad = _split_sections(sections)
    res = _prev_drug_profile(drug, population=population, sections=secs,
                             indication=indication, patient=patient,
                             include_blocks=include_blocks)
    code = ((res.get('error') or {}).get('code') if isinstance(res, dict) else None)
    # A drug with no monograph for the requested population often has the adult one.  Return it
    # with a warning that the dose is the adult's, rather than a bare DRUG_NOT_FOUND that a
    # session answers from memory or repeats (e.g. diclofenamide with population pediatric).
    if code == 'DRUG_NOT_FOUND' and population != 'adult':
        alt = _prev_drug_profile(drug, population='adult', sections=secs,
                                 indication=indication, patient=patient,
                                 include_blocks=include_blocks)
        if alt.get('ok') is not False:
            alt.setdefault('warnings', []).append(
                f'there is no {population} monograph for {drug!r}; the adult monograph is shown '
                f'for reference only. Do not infer or calculate a {population} dose from it.')
            res, code = alt, None
    # No monograph under the name asked: a suggestion is a real monograph title (the herb
    # "ashwagandha" has no Lexicomp monograph at all, which is different).  Try the suggestions
    # that are names, not those that are question pages.
    if code == 'DRUG_NOT_FOUND':
        err = res['error']
        names = []
        for c in (err.get('candidates') or [])[:3]:
            if isinstance(c, dict) and c.get('title'):
                names.append(c['title'])
        for s in (err.get('suggestions') or [])[:6]:
            name = re.sub(r'(?i)\s*[:\-]?\s*(drug information|side effects|interactions|anxiety|'
                          r'pregnancy|dosage|uses|benefits|safety)\b.*$', '', str(s)).strip()
            if name:
                names.append(name)
        for name in dict.fromkeys(names):
            if name.lower() == str(drug).strip().lower():
                continue
            alt = _prev_drug_profile(name, population=population, sections=secs,
                                     indication=indication, patient=patient,
                                     include_blocks=include_blocks)
            if alt.get('ok') is not False:
                alt.setdefault('warnings', []).append(
                    f'read the monograph for {name!r}; {drug!r} itself has no monograph.')
                res, code = alt, None
                break
    # Still nothing: this may be a herb, a supplement or a combination with only a clinical
    # topic.  Name the topics and their ids so the next call can be utd_read, not a repeat.
    if code == 'DRUG_NOT_FOUND':
        try:
            hits = ((topics.search(str(drug), kinds=['clinical', 'drug'], limit=5)
                     .get('data') or {}).get('results') or [])
        except Exception:  # noqa: BLE001 - the search is a hint, not the answer
            hits = []
        if hits:
            res['error']['fallback_topics'] = [
                {'topic_id': h.get('topic_id'), 'title': h.get('title')} for h in hits[:5]]
            res['error']['message'] += (
                '; there is no drug monograph for this name. It may be a herb, supplement or '
                'combination product: read the clinical topic in fallback_topics with utd_read.')
    if isinstance(res, dict) and bad:
        res.setdefault('warnings', []).append(
            'section name(s) not recognised and ignored: ' + ', '.join(bad) +
            '; accepted: ' + ', '.join(sorted(_VALID_SECTIONS)))
    return res


server.drug_profile = _drug_profile_repair

# Re-register utd_drug: the Literal sections of the server's signature reject a synonym before
# the repair above can see it.  The new signature takes any section word; the description is the
# server's own plus what the repair adds.
_drug_doc = getattr(server.utd_drug, '__doc__', '') or (
    'Read a UpToDate/Lexicomp drug monograph by section: dosing, renal, hepatic, older_adult, '
    'contraindications, warnings, boxed_warning, pregnancy, lactation, indications, brand_names, '
    'adverse. drug may be a generic name, a US brand, an exact title or a topic_id; population is '
    'adult, pediatric or patient. Text is verbatim; the server never calculates a dose.')
_drug_doc += ('\n\nsections also accepts the singular and the common synonym (indication, '
              'side_effects, adverse_effects, renal_adjustment); an unrecognised section is '
              'ignored with a warning instead of failing the call. When no drug monograph '
              'exists, the error lists fallback_topics to read with utd_read.')
try:
    server.mcp.remove_tool('utd_drug')
except Exception:  # noqa: BLE001
    pass


async def _utd_drug(drug: str, population: str = 'adult',
                    sections: list[str] | str | None = None,
                    indication: str | None = None,
                    patient: dict | None = None,
                    include_blocks: bool = False):
    # The monograph read is synchronous; keep it off the event loop as the server's @offload did.
    d = await anyio.to_thread.run_sync(
        lambda: server.drug_profile(drug, population, sections, indication, patient,
                                    include_blocks))
    return server._result(d)


_utd_drug.__name__ = 'utd_drug'
_utd_drug.__doc__ = _drug_doc
try:
    server.mcp.add_tool(_utd_drug, name='utd_drug', description=_drug_doc,
                        annotations=getattr(server, '_ReadOnly', None))
except Exception:  # noqa: BLE001 - keep the server's own tool if re-registration is refused
    pass

# ----------------------------------------------------------------- section reading
_orig_read_topic = topics.read_topic
_STOP = {'the', 'and', 'for', 'with', 'from', 'into', 'that', 'this', 'are', 'was', 'were',
         'its', 'has', 'have', 'not', 'but', 'all', 'any', 'one', 'two', 'how', 'what', 'when',
         'which', 'who', 'why', 'can', 'may', 'should', 'could', 'would', 'about', 'than', 'then',
         'these', 'those', 'there', 'their', 'your', 'our', 'section', 'topic'}


def _fts_anchors(topic_id: int, key: str, limit: int = 3) -> list[str]:
    """The topic's sections whose heading or body contains the filter's words, best first."""
    words = [w for w in re.findall(r'[a-z0-9]+', key.lower()) if len(w) > 2 and w not in _STOP]
    if not words:
        return []
    queries = [' '.join('"%s"' % w for w in words[:8]),
               ' OR '.join('"%s"' % w for w in words[:8])]
    for q in queries:
        try:
            rows = topics._idx().execute(
                'SELECT s.anchor FROM sec_fts f JOIN sections s ON s.id = f.rowid '
                'WHERE sec_fts MATCH ? AND s.topic_id = ? ORDER BY bm25(sec_fts) LIMIT ?',
                (q, int(topic_id), limit)).fetchall()
        except Exception:  # noqa: BLE001 - a miss must fall through, not break the tool
            rows = []
        if rows:
            return [r[0] for r in rows]
    return []


def _nearby_sections(topic_id, section, cap: int = 24) -> list[dict]:
    """The sections around the one read: the topic's top-level headings and the hit's siblings.

    A topic is read one section at a time, and the section that answers a decision is often a
    sibling of the one the session's query pointed at.  The server's `read_topic` returns only
    the requested section's text, so nothing tells the session that "Bone mineral density" sits
    beside "Vertebral imaging" in the same topic: a read of topic 2029's vertebral-imaging
    sections never shows the BMD section beside them.  The names and anchors of the nearby
    sections are a map of the topic; they add no fact.
    """
    key = str(section or '').strip()
    if not topic_id or not key or key.lower() in ('all', '*', 'full', 'outline'):
        return []
    try:
        t, terr = topics._resolve_topic(str(topic_id))
    except Exception:  # noqa: BLE001 - a map is a convenience, never a reason to fail a read
        return []
    if terr or not t:
        return []
    try:
        secs = topics._topic_sections(t)
        pick, err = topics._find_section(secs, key, t)
    except Exception:  # noqa: BLE001
        return []
    if err or not pick:
        return []
    hit = pick[0]
    path = hit.get('path') or []
    out: list[dict] = []
    seen = {hit['anchor']}

    def add(s):
        if s['anchor'] in seen or len(out) >= cap:
            return
        seen.add(s['anchor'])
        out.append({'anchor': s['anchor'], 'heading': s['heading'],
                    'level': s['level'], 'chars': s['nchars']})

    for s in secs:                       # the topic's own top-level headings
        if len(s.get('path') or []) == 1:
            add(s)
    for d in range(1, len(path) + 1):    # the hit's siblings at every level above it
        prefix = path[:d]
        for s in secs:
            sp = s.get('path') or []
            if len(sp) == d + 1 and sp[:d] == prefix:
                add(s)
    return out


def _read_topic(topic_id=None, section=None, max_chars=12000, offset=0):
    res = _orig_read_topic(topic_id, section, max_chars, offset)
    if res.get('ok') is not False:
        if section and isinstance(res.get('data'), dict) and res['data'].get('markdown'):
            near = _nearby_sections(topic_id, section)
            if near:
                res['data']['nearby_sections'] = near
                res['data']['nearby_note'] = (
                    'the other sections of this topic, by anchor; a section read shows only its '
                    'own text, so this is the map of what else the topic holds — read the one '
                    'that carries the decision (e.g. a "Bone mineral density", "Dosing" or '
                    '"Summary and Recommendations" heading) before relying on this passage')
        return res
    err = res.get('error') or {}
    code = err.get('code')
    msg = str(err.get('message') or '')
    # A paging call whose offset runs past the end is a session asking for the next page when
    # there is no next page.  An error object ends the read with nothing; return the final page
    # and say that it is the end, so a session that over-estimated the length still gets the
    # text and stops paging.  (Otherwise an offset of 11825 and then 8000 for a 7346-char
    # section would return two errors in a row.)
    m = re.search(r'offset\s+(\d+)\s+is\s+beyond\s+the\s+end\s*\((\d+)\s*chars?\)', msg, re.I)
    if m:
        total = int(m.group(2))
        try:
            size = max(1000, int(max_chars or 12000))
        except (TypeError, ValueError):
            size = 12000
        start = max(0, total - size)
        tail = _orig_read_topic(topic_id, section, size, start)
        if tail.get('ok') is True:
            data = tail.setdefault('data', {})
            data['note'] = (
                f'offset {m.group(1)} is beyond the end of this section ({total} characters); '
                f'the final {min(size, total)} characters are shown and there is no next page. '
                f'Read the passage above, or narrow the section filter.')
            data['total_chars'] = total
            tail.setdefault('warnings', []).append(
                'offset past the end; the final page of the section was returned')
            return tail
        return res
    if code not in ('SECTION_NOT_FOUND', 'AMBIGUOUS_SECTION'):
        return res
    try:
        t, terr = topics._resolve_topic(topic_id)
    except Exception:  # noqa: BLE001
        return res
    if terr or not t:
        return res
    key = str(section or '').strip()
    anchors: list[str] = []
    # An anchor-shaped value from another topic cannot be matched by words; the outline is the
    # useful answer for it.
    if not re.fullmatch(r'[A-Za-z]?\d{1,12}', key):
        anchors = _fts_anchors(t['id'], key, 2)
    if not anchors and code == 'AMBIGUOUS_SECTION':
        anchors = [c.get('anchor') for c in (err.get('candidates') or [])[:2] if c.get('anchor')]
    if not anchors:
        out = _orig_read_topic(topic_id, None, max_chars, offset)
        if out.get('ok'):
            out.setdefault('data', {})['note'] = (
                f'no section of this topic contains {key!r}. The outline is shown; read a section '
                f'by its anchor, or use another source for this decision.')
            out.setdefault('warnings', []).append('section filter not found; outline returned')
        return out
    out = _orig_read_topic(topic_id, anchors[0], max_chars, offset)
    if out.get('ok') is not True:
        return out
    out.setdefault('data', {})['note'] = (
        f'no section heading is {key!r}; this passage of the topic contains its words, best match '
        f'first. The matched anchors were: {", ".join(anchors)}')
    out.setdefault('warnings', []).append('section matched by its words, not by its heading')
    if len(anchors) > 1:
        second = _orig_read_topic(topic_id, anchors[1], max(1000, int(max_chars) // 2), 0)
        if second.get('ok') and second.get('data', {}).get('markdown'):
            out['data']['markdown'] = (out['data'].get('markdown', '') + '\n\n---\n\n'
                                       + second['data']['markdown'])
    return out


server.read_topic = _read_topic

# Re-register utd_read: the server's function rejects a topic and graphic id together and a
# max_chars above 50,000 with a validation error before any repair can run.  The new function
# accepts both forms and clamps the size; the description is the server's own.
_read_doc = getattr(server.utd_read, '__doc__', '') or (
    'Read UpToDate body text as Markdown: a topic outline, a section, or a graphic. '
    'topic_id + section reads that section; graphic_id reads a table. section may be an anchor, '
    'a heading, "summary" or "all". Long text is paged with offset/next_offset.')

try:
    server.mcp.remove_tool('utd_read')
except Exception:  # noqa: BLE001
    pass


async def _utd_read(topic_id: str | None = None, section: str | None = None,
                    graphic_id: str | None = None, max_chars: int = 12000,
                    offset: int = 0):
    try:
        size = max(1000, min(int(max_chars or 12000), 200000))
    except (TypeError, ValueError):
        size = 12000
    try:
        start = max(0, int(offset or 0))
    except (TypeError, ValueError):
        start = 0

    def run():
        if graphic_id and not topic_id:
            return server.read_graphic(graphic_id, size, start)
        if not topic_id:
            return core.error('INVALID_INPUT',
                              'pass topic_id (with an optional section) or graphic_id; a session '
                              'that has a topic id should read it first, then a section by anchor')
        return server.read_topic(topic_id, section, size, start)

    d = await anyio.to_thread.run_sync(run)
    return server._result(d)


_utd_read.__name__ = 'utd_read'
_utd_read.__doc__ = _read_doc
try:
    server.mcp.add_tool(_utd_read, name='utd_read', description=_read_doc,
                        annotations=getattr(server, '_ReadOnly', None))
except Exception:  # noqa: BLE001 - keep the server's own tool if re-registration is refused
    pass

# ----------------------------------------------------------------- calculator option labels
# The server's page parser takes a radio option's visible label from the nearest ancestor with
# text.  When the options of one group sit in the same table cell, that ancestor holds all of
# them, so every option of the group got the same text ("No (0) Yes (1)" for diabetes) and the
# schema's enum was that collective text twice.  A model copies the enum value, the run rejects
# it, and the error's `allowed` list repeats the same unusable string, so the calculation never
# runs.  The aria-label carries the option's own text; the group's value attribute is the page's
# own value.  Use them when the visible labels are collective, and accept the common
# word/boolean/number forms at run time.
import utd_clinical.calc as _calc  # noqa: E402

_orig_describe_calculator = server.describe_calculator
_orig_run_calculator = server.run_calculator


def _norm_label(s) -> str:
    return re.sub(r'\s+', ' ', str(s if s is not None else '').strip()).lower()


def _bare_label(s) -> str:
    return re.sub(r'\s*\([^)]*\)\s*$', '', _norm_label(s)).strip()


def _paren_value(s):
    m = re.search(r'\(([-+]?\d+(?:\.\d+)?)\)\s*$', str(s or '').strip())
    return m.group(1) if m else ''


_UNIT_WORDS = {
    'millimeter': 'mm', 'millimeters': 'mm', 'millimetre': 'mm', 'millimetres': 'mm',
    'centimeter': 'cm', 'centimeters': 'cm', 'centimetre': 'cm', 'centimetres': 'cm',
    'meter': 'm', 'meters': 'm', 'metre': 'm', 'metres': 'm',
    'inch': 'in', 'inches': 'in', 'foot': 'ft', 'feet': 'ft', 'yard': 'yd', 'yards': 'yd',
    'micrometer': 'micm', 'micrometers': 'micm', 'micron': 'micm', 'microns': 'micm',
    'nanometer': 'nm', 'nanometers': 'nm',
}


def _page_value_unit(o) -> str:
    """The unit a page value carries as its third component ("10|0|cm" -> cm).

    The server's calculator parser stores a conversion-factor select as
    ``<factor>|<points>|<unit>`` and takes only the factor for the visible label, so the schema
    showed a length-unit field as "10, 304.8, 25.4, ..." and rejected "mm".  The unit is the
    page's own third component.
    """
    parts = str(o.get('value') or '').split('|')
    if len(parts) >= 3:
        unit = parts[2].strip()
        if unit and not re.fullmatch(r'[-+]?\d+(?:\.\d+)?', unit) and unit not in ('#', '-'):
            return unit
    return ''


def _option_display(o) -> str:
    """The label a model should send: the unit word when the visible label is its factor."""
    label = str(o.get('label') or '')
    unit = _page_value_unit(o)
    if unit and re.fullmatch(r'[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', label.strip()):
        return unit
    return label


def _candidates(o) -> list[str]:
    out = [o.get('label'), o.get('value')]
    out += list(o.get('aliases') or [])
    unit = _page_value_unit(o)
    if unit:
        out.append(unit)
    for c in list(out):
        w = _UNIT_WORDS.get(str(c or '').strip().lower())
        if w:
            out.append(w)
    return [str(c) for c in out if c is not None and str(c).strip()]


def _collective_label(lab, labels: list[str]) -> bool:
    """Whether a radio option's label is the whole group's text, not this option's own.

    The server's parser takes the nearest ancestor with text, which for a group laid out in one
    table cell is every option's text.  The signs are: a page value separator ("Yes|1"), more than
    one point value in one label ("No (0) Yes (1)"), a label duplicated in the group, or a label
    that contains another option's whole label.  A full phrase that merely shares a word with a
    neighbouring option ("Answers both correctly" / "Answers one correctly") is not collective.
    """
    b = _norm_label(lab)
    if '|' in b:
        return True
    if len(re.findall(r'\(\s*[-+]?\d+(?:\.\d+)?\s*(?:points?|pts?)?\s*\)', b)) > 1:
        return True
    return any(x and x != b and x in b for x in labels)


def _option_label(o, labels: list[str], used: set[str]) -> str:
    """A single option's own label, from the page's visible text, aria text or value."""
    value = str(o.get('value') or '')
    paren = value.split('|', 1)[1] if '|' in value else ''
    derived = value.split('|', 1)[0].strip()
    if derived and paren and re.fullmatch(r'[-+]?\d+(?:\.\d+)?', paren):
        derived = f'{derived} ({paren})'
    ordered = list(o.get('aliases') or []) + [derived] + [o.get('label')]
    for c in ordered:
        c = re.sub(r'\s+', ' ', str(c or '').strip())
        if not c or c.lower() in used:
            continue
        if _collective_label(c, labels):
            continue
        return c
    return ''


def _split_group_label(lab: str, n: int) -> list[str]:
    """A group label that is the group's options run together ("Yes No", "No (0) Yes (1)")."""
    raw = re.sub(r'\([^)]*\)', ' ', str(lab or '')).strip()
    toks = re.findall(r"[A-Za-z][A-Za-z0-9/'-]*", raw)
    if len(toks) == n and len({t.lower() for t in toks}) == n:
        return toks
    return []


def _group_labels(opts, labels: list[str]) -> list[str] | None:
    """Distinct labels for the whole group, or None when the page text does not separate them."""
    norm = [_norm_label(lab) for lab in labels]
    derived = [_option_label(o, norm, set()) for o in opts]
    if not all(derived) or len({d.lower() for d in derived if d}) < len(derived):
        # The server's parser took the group's shared cell text for every option.  When that
        # text is the options run together, split it; a partial rewrite would be worse than the
        # original because only some options would change.
        if len(set(labels)) < len(labels):
            coll = max(set(labels), key=labels.count)
        else:
            coll = next((lab for lab in labels if _collective_label(lab, norm)), '')
        split = _split_group_label(coll, len(opts)) if coll else []
        if split:
            derived = split
    if all(derived) and len({d.lower() for d in derived}) == len(derived):
        return derived
    return None


def _fix_calc_describe(d):
    if not isinstance(d, dict) or d.get('ok') is False:
        return d
    fields = d.get('fields') or []
    props = (d.get('input_schema') or {}).get('properties') or {}
    for f in fields:
        if f.get('type') not in ('radio', 'select'):
            continue
        opts = f.get('options') or []
        labels = [str(o.get('label') or '') for o in opts]
        norm = [_norm_label(lab) for lab in labels]
        collective = len(set(labels)) < len(labels) or any(
            _collective_label(lab, norm) for lab in labels)
        if collective:
            fixed = _group_labels(opts, labels)
            if fixed:
                for o, new in zip(opts, fixed):
                    o['label'] = new
        key = f.get('key')
        prop = props.get(key)
        if prop is not None and opts:
            prop['enum'] = [_option_display(o) for o in opts]
            prefix = f.get('label') + ': ' if f.get('label') else ''
            if len(opts) <= 10:
                prop['description'] = (prefix + 'one of: '
                                       + ', '.join(repr(_option_display(o)) for o in opts))
            else:
                prop['description'] = prefix + 'one of the listed options'
    return d


def _describe_calculator(cid):
    return _fix_calc_describe(_orig_describe_calculator(cid))


def _canonical_value(desc, key, value):
    """Map a form a model commonly sends to the option label the page expects."""
    fields = {f.get('key'): f for f in (desc.get('fields') or [])}
    f = fields.get(key)
    if not f or f.get('type') not in ('radio', 'select'):
        return value
    opts = f.get('options') or []
    if not opts:
        return value
    v = _norm_label(value)
    v = _UNIT_WORDS.get(v, v)
    if v in ('', 'none', 'null'):
        return value
    # exact option label, page value or aria alias
    for o in opts:
        if any(_norm_label(c) == v for c in _candidates(o)):
            return o.get('label')
    # without a trailing parenthetical / point value: 'Male (2)' -> 'male', '2' -> 'male (2)'
    bare = _bare_label(v)
    hits = []
    for o in opts:
        cands = _candidates(o)
        if any(_bare_label(c) == bare and bare for c in cands) or \
                (v and any(_paren_value(c) and _paren_value(c) == v for c in cands)):
            hits.append(o.get('label'))
    if len(hits) == 1:
        return hits[0]
    # yes/no as bool, 0/1 or a word
    if isinstance(value, bool) or (isinstance(value, (int, float)) and value in (0, 1)):
        word = 'yes' if bool(value) else 'no'
        hits = [o.get('label') for o in opts if _bare_label(o.get('label')) == word]
        if len(hits) == 1:
            return hits[0]
    for word, forms in (('yes', ('yes', 'y', 'true', 'present', 'positive')),
                        ('no', ('no', 'n', 'false', 'absent', 'negative'))):
        if bare in forms:
            hits = [o.get('label') for o in opts if _bare_label(o.get('label')) == word]
            if len(hits) == 1:
                return hits[0]
    return value


def _run_calculator(cid, inputs):
    if isinstance(inputs, dict):
        desc = _describe_calculator(cid)
        if desc.get('ok') is not False:
            fixed = {}
            for k, v in inputs.items():
                if v is None or v == '':
                    # an empty value is not an answer; the server's run reports the missing
                    # required input instead of rejecting the whole call on a null
                    continue
                fixed[k] = _canonical_value(desc, k, v)
            inputs = fixed
    return _orig_run_calculator(cid, inputs)


server.describe_calculator = _describe_calculator
server.run_calculator = _run_calculator

# ----------------------------------------------------------------- calculator search
# The server's search keeps a calculator only when its title carries *every* word of the query as
# a substring.  A model's natural query therefore returns nothing: "pretest probability coronary
# artery disease obstructive", "coronary artery disease risk score" and "10-year cardiovascular
# risk ASCVD pooled cohort" each come back `results: []`, and the session loses the calculator it
# needs.  A miss now falls back to the titles that carry the most of the query's content words,
# best first, and the answer says it was a fallback; a query that already matched is answered
# exactly as the server answers it.
_CALC_SEARCH_STOP = frozenset('''calculator calculators score scores risk assessment adult adults
    patient patients of in on the a an for and or to with versus vs 10 30 year years
    conventional si units patient education'''.split())


def _search_calculators(query: str = '', limit: int = 10) -> dict:
    try:
        res = _orig_search_calculators(query, limit)
    except Exception:  # noqa: BLE001 - a failure of the server's search is the answer
        return _orig_search_calculators(query, limit)
    q = (query or '').strip()
    if (res or {}).get('total') or not q:
        return res
    words = [w for w in _calc.norm(q).split() if len(w) > 1 and w not in _CALC_SEARCH_STOP]
    if not words:
        words = [w for w in _calc.norm(q).split() if len(w) > 1]
    if not words:
        return res
    try:
        titles = _calc.calculator_map()
    except Exception:  # noqa: BLE001
        return res
    scored = []
    for cid, title in titles.items():
        nt = _calc.norm(title)
        present = sum(1 for w in words if w in nt)
        if not present:
            continue
        scored.append((present, 1 if nt.startswith(words[0]) else 0, len(title), cid, title))
    if not scored:
        return res
    scored.sort(key=lambda x: (-x[0], -x[1], x[2]))
    best = scored[0][0]
    keep = [x for x in scored if x[0] >= max(1, best - 1)][:max(1, min(int(limit or 10), 10))]
    return {'results': [{'calculator_id': cid, 'title': title}
                        for _n, _p, _l, cid, title in keep],
            'total': len(keep),
            'note': (f'no calculator title carried every word of "{q}"; the titles carrying the '
                     f'most of the words shown, best first (a title that matches all of them '
                     'comes back with no note)')}


try:
    _orig_search_calculators = server.search_calculators
except AttributeError:  # noqa: BLE001 - a changed utd_clinical module must not stop the service
    _orig_search_calculators = None
if _orig_search_calculators is not None:
    server.search_calculators = _search_calculators
    try:
        _calc.search_calculators = _search_calculators
    except Exception:  # noqa: BLE001
        pass
try:
    _calc.describe_calculator = _describe_calculator
    _calc.run_calculator = _run_calculator
except Exception:  # noqa: BLE001 - a changed utd_clinical module must not stop the service
    pass

# ----------------------------------------------------------------- server instructions
# The UpToDate server's `initialize` instructions named the tools as `utd_search`,
# `utd_read`, ... The harness prefixes a tool with its MCP server name, so a session sees
# `mcp__utd__utd_search`, and a call to the bare name is an unknown tool: a session that follows
# that sentence loses a turn to `unknown tool "utd_search"`.  The instruction text is the
# server's, not the snapshot's, so the plugin corrects the names; the tools themselves and the
# snapshot are unchanged.
try:
    mcp_instructions.apply(server.mcp)
except Exception:  # noqa: BLE001 - a changed utd_clinical module must not stop the service
    pass


def _main() -> None:
    """The server's main(), with the worker processes routed through mcp_launch.py.

    With MCP_WORKERS>1 the server's own main() starts uvicorn with the factory string
    `utd_clinical.server:create_app`; each worker imports that module itself, so the instruction
    repair above (made in this parent process) would not reach it.  The plugin's
    `mcp_launch:create_app` applies the repair in each worker and then builds the same app.
    """
    try:
        mcp_instructions.apply(server.mcp)
    except Exception:  # noqa: BLE001
        pass
    transport = os.environ.get('MCP_TRANSPORT', 'stdio')
    if transport in ('streamable-http', 'http'):
        host = os.environ.get('MCP_HOST', '127.0.0.1')
        port = int(os.environ.get('MCP_PORT', '8010'))
        workers = int(os.environ.get('MCP_WORKERS', '1'))
        server.mcp.settings.host, server.mcp.settings.port = host, port
        if workers > 1:
            import uvicorn
            os.environ['PYTHONPATH'] = (os.path.dirname(os.path.abspath(__file__))
                                        + os.pathsep + os.environ.get('PYTHONPATH', ''))
            uvicorn.run('mcp_launch:create_app', factory=True, host=host, port=port,
                        workers=workers, log_level='info')
        else:
            server._warm_in_background()
            server.mcp.run(transport='streamable-http')
    else:
        server._warm_in_background()
        server.mcp.run(transport='stdio')


if __name__ == '__main__':
    _main()
