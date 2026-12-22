/**
 * get-reference: the `get_reference` tool of med-e1.
 *
 * Read a document found by the search, or a PubMed record, section by section.  The tool's answer comes from the medref service (the `medref` plugin), which serves this
 * tool's route with the Python part in server/; the text the model reads is formatted here.
 */
import { fileURLToPath } from 'node:url'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'get-reference'
export const inject = ['tools', 'medref']

let client = null
const call = (...args) => client.call(...args)
const placeholderId = id => client.placeholderId(id)

function docText(d) {
  const lines = [`${d.title}${d.subtitle ? ' — ' + d.subtitle : ''}`,
    `source: ${d.source_label} (${d.year}); kind: ${d.kind}; licence: ${d.license}`]
  if (d.updated) lines.push(`last updated: ${d.updated}`)
  if (d.url) lines.push(`url: ${d.url}`)
  if (d.note) lines.push('', d.note)
  if (d.sections?.length) lines.push(`sections returned: ${d.sections.length} of ${d.sections_total}`)
  if (d.matches?.length) {
    lines.push('', `Matching documents (${d.matches.length}):`)
    for (const m of d.matches) lines.push(`- ${m.id} — ${m.title}`)
    lines.push('', 'Call get_reference again with one of these ids and a section heading.')
  }
  if (d.headings?.length) {
    // The server sends the note that explains the miss (including a document whose term is
    // absent).  A long or page-only heading list is not a reading list: show a few, not 60.
    const total = d.headings_total || d.headings.length
    const pageLike = d.headings.filter(h => /(?:^|\| )p\. \d+/.test(h)).length >= Math.max(10, d.headings.length * 0.6)
    if (pageLike) {
      // The note already says the term is absent and that the book is paginated; a page list
      // would only invite guessing page numbers.
    } else if (total <= 40) {
      lines.push('', `The document has these sections (${total}):`)
      for (const h of d.headings) lines.push(`- ${h}`)
    } else {
      lines.push('', `The document has ${total} sections; first: ` + d.headings.slice(0, 5).join(' | '))
    }
  }
  for (const s of d.sections || []) lines.push('', `## ${s.heading}`, s.text)
  return lines.join('\n')
}

export function apply(ctx) {
  client = ctx.medref.client
  ctx.effect(() => ctx.medref.registerFragment({
    plugin: 'get-reference', path: fileURLToPath(new URL('./server/get_reference.py', import.meta.url)),
  }))
  ctx.tools.register(defineTool({
    name: 'get_reference',
    description: 'Read a document found with search_medical_references, or a PubMed record by its id: ' +
      'pass a hit id (a `statpearls:article-…` id is a full StatPearls chapter in the index), a PMID as ' +
      '`pmid:12345678`, a PMC id (`PMC1234567`), or a StatPearls chapter as `NBK532913` (all ids are ' +
      'printed by pubmed_search). For a journal article it returns the abstract and, when the article is ' +
      'open access, its full-text passages (read from PubMed Central or Europe PMC; without a section filter ' +
      'the opening paragraphs), so a record with no abstract is still readable. For an NBK id it returns the full StatPearls chapter text (definition, ' +
      'epidemiology, history and physical, evaluation, treatment/management, differential, prognosis), not ' +
      'just the abstract; use it on any clinical topic to read the review the examination questions follow. ' +
      'Returns the document metadata (source, version/date, licence) and its sections, optionally only the ' +
      'sections matching a filter (for example "treatment", "evaluation", "indications", "dosage", ' +
      '"Table 4", "p. 30", "out-of-office"). When no heading matches the filter it returns the passages of ' +
      'the document that contain its words, so a PDF guideline page with no real heading is still readable; ' +
      'a match deep inside a long table or page group is shown as the passage around the match, not as the ' +
      'start of the section, and the note says so. ' +
      'For an ICD-10-CM code, pass `icd10:M17` for the three-character category (the whole category, ' +
      'with every code in it) or `icd10:M171` / `icd10:M17.1` for one code\'s own section; a code ' +
      'that is not billable says so. ' +
      'For an acr-ac hit, read the "— recommendation" section for the procedures rated 7-9 and the ' +
      '"— procedures" section for the full rating table of that variant. An id that is a source and a year ' +
      '(`aha:2021`) lists that source\'s documents of that year with their ids; a numeric id typed one digit ' +
      'wrong returns the nearest numbers, and a page reference is read from the page group that covers it. ' +
      'A page path typed from the source\'s site (a URL-shaped id ending in the document\'s name) is ' +
      'resolved to the indexed document with the same last path segment when there is exactly one; a ' +
      'chapter id with the right chapter number and a guessed title (goodman:28-Drugs-of-Abuse) is read ' +
      'from the one indexed chapter of that source with that number. ' +
      'Use it before relying on a snippet.',
    parameters: {
      id: { type: 'string', required: true, description: 'a search hit id, or a PubMed record: pmid:12345678, NBK532913, PMC1234567, or the bare 8-digit PMID' },
      section: { type: 'string', description: 'only sections whose heading or text contains this text; a miss returns the best-matching passages' },
      max_chars: { type: 'number', description: 'maximum characters returned (default 60000)' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const id = String(args.id ?? '')
      // The hit numbers of the last search ("3", "#3", "[3]") are a short form a model can emit
      // when a long document id is hard to reproduce.
      const hitNo = /^\s*#?\[?(\d{1,2})\]?\s*$/.exec(id)
      if (hitNo && client.lastHits.length) {
        const n = Number(hitNo[1])
        if (n >= 1 && n <= client.lastHits.length) {
          const h = client.lastHits[n - 1]
          const d = await call('/get', {
            id: h.id, section: args.section || '', max_chars: args.max_chars || 60000,
          }, exec, 150000)
          return `Read hit ${n} of your last search_medical_references call: ${h.id} — ${h.title}\n\n` +
            docText(d)
        }
      }
      // A long value is not an id but a phrase (a model sometimes pastes a sentence into `id`).
      // Rather than a bare "looks like a phrase" error, answer with the session's own hits or
      // the instruction, so the next call can succeed.
      if (id.length > 240) {
        const lines = ['The `id` argument is a phrase, not a document id; nothing was read. Pass the id line printed under a search hit.']
        if (client.lastHits.length) {
          lines.push('Your last search_medical_references call returned these documents:')
          client.lastHits.slice(0, 8).forEach((h, i) => lines.push(`[${i + 1}] ${h.id} — ${h.title}${h.section ? ` (${h.section})` : ''}`))
        } else {
          lines.push('Call search_medical_references first, then pass one of its ids.')
        }
        return lines.join('\n')
      }
      if (placeholderId(args.id)) {
        if (client.lastHits.length) {
          // A model that cannot emit the long id may type the parameter name over and over.
          // A clearer message does not help it; read the
          // top hit of its own last search, say which document was read, and list the other ids
          // so the next call can choose.  This is the session's own last search, not a stored
          // answer or a guess at the task.
          const h = client.lastHits[0]
          const d = await call('/get', {
            id: h.id, section: args.section || '', max_chars: args.max_chars || 60000,
          }, exec, 150000)
          return `The \`id\` argument is ${JSON.stringify(args.id)}, the parameter name, not a document id. ` +
            'The top result of your last search_medical_references call was read instead: ' +
            `${h.id} — ${h.title}${h.section ? ` (${h.section})` : ''}.\n` +
            'If you meant another document, call get_reference again with one of these ids: ' +
            client.lastHits.slice(0, 8).map(x => x.id).join(', ') + '\n\n' + docText(d)
        }
        return 'The `id` argument must be a document id returned by search_medical_references ' +
          '(for example idsa:pdf/... or statpearls:article-12345), not the parameter name. ' +
          'Call search_medical_references first and pass the id printed under a hit.'
      }
      return docText(await call('/get', {
        id: args.id, section: args.section || '', max_chars: args.max_chars || 60000,
      }, exec, 150000))
    },
  }))
}
