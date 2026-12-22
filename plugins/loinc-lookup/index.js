/**
 * loinc-lookup: the `loinc_lookup` tool of med-e1.
 *
 * Resolve a laboratory test to its LOINC code, or a code to its term.  The tool's answer comes from the medref service (the `medref` plugin), which serves this
 * tool's route with the Python part in server/; the text the model reads is formatted here.
 */
import { fileURLToPath } from 'node:url'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'loinc-lookup'
export const inject = ['tools', 'medref']

let client = null
const call = (...args) => client.call(...args)

function loincText(d) {
  const lines = [`LOINC (Regenstrief Institute), ${d.version}; licence: ${d.license}`,
    `query: ${JSON.stringify(d.query)}`]
  if (!d.matches?.length) {
    if (d.note) lines.push('', d.note)
    return lines.join('\n')
  }
  lines.push('', `${d.matches.length} LOINC term(s):`)
  d.matches.forEach((m, i) => {
    lines.push('', `[${i + 1}] ${m.code} — ${m.long_name}`)
    const parts = [m.component && `component: ${m.component}`,
      m.property && `property: ${m.property}`,
      m.time_aspect && m.time_aspect !== 'Pt' && `time: ${m.time_aspect}`,
      m.system && `system: ${m.system}`,
      m.scale && `scale: ${m.scale}`,
      m.method && `method: ${m.method}`,
      m.class && `class: ${m.class}`,
      m.status && `status: ${m.status}`].filter(Boolean)
    lines.push('    ' + parts.join(' | '))
    const units = [m.units && `example unit: ${m.units}`,
      m.common_test_rank ? `common test rank: ${m.common_test_rank}` : ''].filter(Boolean)
    if (units.length) lines.push('    ' + units.join(' | '))
    if (m.also_known_as?.length) lines.push(`    also known as: ${m.also_known_as.join('; ')}`)
  })
  if (d.note) lines.push('', d.note)
  return lines.join('\n')
}

export function apply(ctx) {
  client = ctx.medref.client
  ctx.effect(() => ctx.medref.registerFragment({
    plugin: 'loinc-lookup', path: fileURLToPath(new URL('./server/loinc_lookup.py', import.meta.url)),
  }))
  ctx.tools.register(defineTool({
    name: 'loinc_lookup',
    description: 'Resolve a laboratory test to its LOINC code, or a LOINC code to its term: the ' +
      'code, the six-part name (component, property, time, system, scale, method), the example ' +
      'unit, the status and LOINC\'s own common-test rank. Use it before an EHR/FHIR Observation ' +
      'search that takes a LOINC `code` (guessing the code returns nothing while the result is in ' +
      'the record), and when a lab result must be read with the code and unit the record uses. ' +
      'The query is the test name, a synonym or an acronym a clinician writes: "parathyroid ' +
      'hormone", "PTH", "ferritin", "transferrin saturation", "HbA1c", "TSH", "basic metabolic ' +
      'panel", "BMP", "ESR"; a name followed by its own initials ("vasoactive intestinal peptide ' +
      'VIP") is read as one concept. LOINC spells many tests differently from the ward (Parathyrin for ' +
      'parathyroid hormone, Iron saturation for transferrin saturation), so read the candidates\' ' +
      'system, scale and method and choose the one that matches the specimen and the result ' +
      '(serum vs urine, mass vs moles, a method-specific vs an unspecified term). It returns ' +
      'terminology, not a reference range: the record\'s own unit and range go with the value. If ' +
      'the ACTIVE code returns nothing from a record although the test was done, the record may carry ' +
      'another code for the same component (a newer LOINC Measurement/TRIAL term, an older code or a ' +
      'local one): the other codes for the component are listed, and a narrow date window shows the ' +
      'record\'s own code.',
    parameters: {
      query: { type: 'string', required: true, description: 'a test name, synonym or acronym (e.g. parathyroid hormone, PTH, ferritin, transferrin saturation, HbA1c, BMP, ESR), or a LOINC code such as 2731-8' },
      limit: { type: 'number', description: 'number of candidate terms (1-25, default 8)' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      return loincText(await call('/loinc', {
        query: args.query || '', limit: args.limit || 8,
      }, exec))
    },
  }))
}
