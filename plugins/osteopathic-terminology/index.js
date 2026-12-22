/**
 * osteopathic-terminology: the `osteopathic_terminology` tool of med-e1.
 *
 * Read the AACOM Glossary of Osteopathic Terminology.  The tool's answer comes from the medref service (the `medref` plugin), which serves this
 * tool's route with the Python part in server/; the text the model reads is formatted here.
 */
import { fileURLToPath } from 'node:url'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'osteopathic-terminology'
export const inject = ['tools', 'medref']

let client = null
const call = (...args) => client.call(...args)

function omtText(d) {
  const src = d.source || {}
  const lines = [`Osteopathic terminology — ${src.title || 'AACOM Glossary of Osteopathic Terminology'} ` +
    `(${src.publisher || 'AACOM'}, ${src.year || '2017'}); read from ${d.origin || 'the published glossary'}.`,
    `licence: ${src.license || 'see the source'}`]
  if (!d.terms?.length && !d.related_passages?.length) {
    lines.push('', d.note || 'No glossary term matched.')
    return lines.join('\n')
  }
  for (const t of d.terms || []) {
    if (!t.definition) {
      lines.push(`- ${t.term}${t.page ? ` (p. ${t.page})` : ''}`)
      continue
    }
    lines.push('', `## ${t.term}${t.page ? ` (p. ${t.page})` : ''}`, t.definition)
  }
  for (const p of d.related_passages || []) {
    lines.push('', `### ${p.title}${p.section ? ` — ${p.section}` : ''}`,
      `${p.source_label} (${p.version}); licence: ${p.license}`,
      p.passage, p.url ? `read: get_reference with id ${p.id}` : '')
  }
  if (d.note) lines.push('', d.note)
  return lines.join('\n')
}

export function apply(ctx) {
  client = ctx.medref.client
  ctx.effect(() => ctx.medref.registerFragment({
    plugin: 'osteopathic-terminology', path: fileURLToPath(new URL('./server/osteopathic_terminology.py', import.meta.url)),
  }))
  ctx.tools.register(defineTool({
    name: 'osteopathic_terminology',
    description: 'Read the AACOM Glossary of Osteopathic Terminology (Third Edition, 2017), the standard ' +
      'nomenclature for somatic dysfunction, spinal and sacral notation, cranial strain patterns, Fryette ' +
      'type I/II motion, and named OMT techniques (muscle energy, counterstrain, HVLA, myofascial release, ' +
      'BLT, Still, cranial). Use it on an osteopathic item to read the exact definition and findings of the ' +
      'dysfunction or technique before mapping the stem into notation; it returns the term, its definition, ' +
      'the glossary page, and the passages of Savarese OMT Review and Foundations of Osteopathic Medicine ' +
      'that state the motion rule or technique positioning for the same term (each with its edition and page). ' +
      'An item that names an organ or a body region rather than a glossary term ("pancreas", "viscerosomatic ' +
      'level of the stomach", "Chapman point") is answered from those textbooks\' own tables, whose row carries ' +
      'the anterior and posterior point or the spinal level; read that row. ' +
      'A query is a term or a few words ("sacral torsion", "left on right", "vertical strain", ' +
      '"cranial flexion", "Fryette type II", "muscle energy", "Chapman pancreas"). Omit the query to list terms. The glossary ' +
      'is the nomenclature standard; the textbooks state the technique, and neither overrides the other on ' +
      'its own subject.',
    parameters: {
      query: { type: 'string', description: 'a term or a few words, e.g. "sacral torsion", "left on right", "vertical strain", "cranial flexion", "Fryette type II"; omit to list terms' },
      limit: { type: 'number', description: 'number of entries (1-15, default 6)' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      return omtText(await call('/omt', { query: args.query || '', limit: args.limit || 6 }, exec, 150000))
    },
  }))
}
