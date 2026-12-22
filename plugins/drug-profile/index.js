/**
 * drug-profile: the `drug_profile` tool of med-e1.
 *
 * What the drug sources say about a drug, safety first: identity, label, monograph sections.  The tool's answer comes from the medref service (the `medref` plugin), which serves this
 * tool's route with the Python part in server/; the text the model reads is formatted here.
 */
import { fileURLToPath } from 'node:url'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'drug-profile'
export const inject = ['tools', 'medref']

let client = null
const call = (...args) => client.call(...args)

function drugText(d) {
  const lines = [`Drug profile for ${JSON.stringify(d.query)} (focus: ${d.focus})`]
  if (!d.documents?.length) {
    if (d.suggestions?.length) {
      lines.push('', 'The closest RxNorm names are: ' + d.suggestions.join(', ') + '.',
        'Pass one of them as `name` to read its profile.')
    }
    if (d.note) lines.push('', d.note)
    else lines.push('', 'No DrugBank document, FDA label or FDA enforcement record matched that name.')
    return lines.join('\n')
  }
  for (const doc of d.documents) {
    lines.push('', `=== ${doc.title}${doc.subtitle ? ' — ' + doc.subtitle : ''} [${doc.id}]`)
    lines.push(`source: ${doc.source_label} (${doc.year}); licence: ${doc.license}`)
    if (doc.url) lines.push(`url: ${doc.url}`)
    for (const s of doc.sections) lines.push('', `## ${s.heading}`, s.text)
  }
  if (d.note) lines.push('', d.note)
  if (!d.documents.some(doc => String(doc.id || '').startsWith('openfda-enforcement:'))) {
    lines.push('', 'Check the sections that decide the question (indications, dose, contraindications, warnings, interactions) in both DrugBank and the FDA label when they are present.')
  }
  return lines.join('\n')
}

export function apply(ctx) {
  client = ctx.medref.client
  ctx.effect(() => ctx.medref.registerFragment({
    plugin: 'drug-profile', path: fileURLToPath(new URL('./server/drug_profile.py', import.meta.url)),
  }))
  ctx.tools.register(defineTool({
    name: 'drug_profile',
    description: 'Look up a drug by generic or brand name and return what the sources say about it: its RxNorm ' +
      'identity (RxCUI and ingredient(s), so a brand or combination product resolves), DrugBank ' +
      'pharmacology, mechanism, targets, class/ATC codes, interactions and toxicity, and the FDA label ' +
      '(indications, dosage, contraindications, warnings, adverse reactions, pregnancy) from DailyMed or, when ' +
      'that label is not in the monthly slice, the live openFDA label. Use before advising a drug, dose, ' +
      'interaction or contraindication, and to check a drug family ("which class is this drug"). ' +
      'A brand name RxNorm has retired is still resolved to its ingredient and marked obsolete in the ' +
      'identity, so a name a person uses outside the US (Brufen) reaches ibuprofen. A name no monograph or ' +
      'label holds returns the nearest RxNorm names and, when the FDA has one, the product\'s enforcement ' +
      'record (a recall, withdrawal or safety alert, which is how an unapproved or tainted supplement is ' +
      'identified), never a bare error. A supplement, vitamin, mineral or botanical with no monograph or ' +
      'label is answered from its NIH ODS fact sheet (health-professional page first), with its Efficacy, ' +
      'Safety and Updated date, instead of an unrelated FDA label that merely lists the name. ' +
      'Safety is read first: the answer orders the RxNorm identity, the FDA label and then DrugBank, and ' +
      'within a label it puts contraindications, boxed warning, warnings, interactions and adverse reactions ' +
      'before dose and indications. The answer as a whole stays within max_chars; a section cut at that ' +
      'limit says so, and asking again with `focus` reads the rest of that section. The label is looked up ' +
      'under the RxNorm ingredient and the "A and B" form of a combination, so a non-US synonym ' +
      '(diclofenamide) or a brand (Coartem) reaches its label.',
    parameters: {
      name: { type: 'string', required: true, description: 'generic or brand drug name' },
      focus: { type: 'string', description: 'optional: indications, dosage, contraindications, warnings, interactions, adverse, pregnancy, pharmacology, class, all' },
      max_chars: { type: 'number', description: 'maximum characters returned (default 9000)' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      return drugText(await call('/drug', {
        name: args.name, focus: args.focus || '', max_chars: args.max_chars || 9000,
      }, exec))
    },
  }))
}
