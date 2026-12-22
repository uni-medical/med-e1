/**
 * drug-recall: the `drug_recall` tool of med-e1.
 *
 * The FDA's enforcement records (recalls, withdrawals, safety alerts) for a product.  The tool's answer comes from the medref service (the `medref` plugin), which serves this
 * tool's route with the Python part in server/; the text the model reads is formatted here.
 */
import { fileURLToPath } from 'node:url'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'drug-recall'
export const inject = ['tools', 'medref']

let client = null
const call = (...args) => client.call(...args)

function recallText(d) {
  const lines = [`FDA enforcement records for ${JSON.stringify(d.query)} (openFDA, ${d.source}${d.last_updated ? `, file updated ${d.last_updated}` : ''})`]
  if (!d.records?.length) {
    lines.push('', `No FDA enforcement record matches ${JSON.stringify(d.query)}.`,
      'That is not evidence that the product is safe: the FDA enforcement file covers products the FDA regulates in the United States, and an unlisted product may be unapproved, foreign or simply not recalled.')
    if (d.note) lines.push('', d.note)
    return lines.join('\n')
  }
  lines.push('', `${d.records.length} of ${d.total} matching record(s), newest report first:`)
  for (const r of d.records) {
    lines.push('')
    for (const [k, v] of Object.entries(r)) {
      if (k === 'Product') lines.push(`=== ${v}`)
      else if (v) lines.push(`  ${k}: ${v}`)
    }
  }
  if (d.note) lines.push('', d.note)
  lines.push('', 'Read the classification (Class I is the most serious), the status and the report date; cite the recall number.')
  return lines.join('\n')
}

export function apply(ctx) {
  client = ctx.medref.client
  ctx.effect(() => ctx.medref.registerFragment({
    plugin: 'drug-recall', path: fileURLToPath(new URL('./server/drug_recall.py', import.meta.url)),
  }))
  ctx.tools.register(defineTool({
    name: 'drug_recall',
    description: 'Check the FDA\'s enforcement records (recalls, market withdrawals, safety alerts) for a drug, ' +
      'supplement, herbal product or other named product: the product description, the reason for the ' +
      'recall, its Class I/II/III classification, status, report date, recalling firm, distribution and ' +
      'recall number, newest first. Use it when a person names a product you cannot identify, asks whether ' +
      'a medicine or supplement has been recalled or is safe to take, or describes a supplement that may ' +
      'contain an undeclared drug; also use it after drug_profile says no monograph or label matches, since ' +
      'a tainted product is identified by its enforcement record, not by a monograph. The source is openFDA ' +
      '(U.S. Government work, public domain), live at call time; a miss is stated plainly, and no record is ' +
      'not evidence that a product is safe.',
    parameters: {
      name: { type: 'string', required: true, description: 'a product, brand, generic or firm name to search the FDA enforcement records for' },
      limit: { type: 'number', description: 'number of records to return, 1-20 (default 6)' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      return recallText(await call('/recall', {
        name: args.name, limit: args.limit || 6,
      }, exec))
    },
  }))
}
