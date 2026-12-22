/**
 * clinvar-lookup: the `clinvar_lookup` tool of med-e1.
 *
 * Look up the ClinVar classification of a germline variant or a gene.  The tool's answer comes from the medref service (the `medref` plugin), which serves this
 * tool's route with the Python part in server/; the text the model reads is formatted here.
 */
import { fileURLToPath } from 'node:url'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'clinvar-lookup'
export const inject = ['tools', 'medref']

let client = null
const call = (...args) => client.call(...args)

function clinvarText(d) {
  const lines = ['ClinVar (NCBI), ' + d.version + '; licence: ' + d.license]
  if (d.note) lines.push('', d.note)
  if (d.gene) {
    lines.push('', `Gene ${d.gene}: ${d.variant_count} indexed GRCh38 variation(s).`)
    const counts = Object.entries(d.classification_counts || {})
      .map(([k, v]) => `${k}: ${v}`).join('; ')
    if (counts) lines.push(`Classification counts: ${counts}`)
  }
  if (d.conditions?.length) {
    lines.push('', 'Conditions named by this gene\'s pathogenic/likely-pathogenic variants:')
    for (const c of d.conditions) lines.push(`- ${c.condition} (${c.variants} variant(s))`)
  }
  if (d.genes?.length) {
    lines.push('', 'Genes with pathogenic/likely-pathogenic variants for the condition:')
    for (const g of d.genes) lines.push(`- ${g.gene}: ${g.pathogenic_variants} variant(s)`)
  }
  if (!d.variants?.length) {
    lines.push('', 'No variant in the indexed ClinVar release matches that query. That is not evidence that '
      + 'the variant is benign: check the gene and the HGVS spelling, and read the gene-disease source '
      + '(search_medical_references, source orphanet or statpearls) instead.')
    return lines.join('\n')
  }
  lines.push('', `Variants (${d.variants.length} shown${d.variant_count ? ` of ${d.variant_count} matching` : ''}):`)
  for (const v of d.variants) {
    lines.push('', `[${v.variation_id}] ${v.gene} ${v.hgvs}`)
    lines.push(`    classification: ${v.significance}`)
    lines.push(`    review status: ${v.review}`)
    if (v.conditions) lines.push(`    conditions: ${v.conditions}`)
    const loc = [v.chrom && `chr${v.chrom}`, v.pos, v.rsid && `rs${v.rsid}`].filter(Boolean).join(':')
    if (loc) lines.push(`    location: ${loc}${v.evaluated_sort ? `; last evaluated ${v.evaluated_sort}` : ''}`)
  }
  lines.push('', 'Read the review status before relying on a classification; a VUS or a conflicting '
    + 'classification is not a diagnosis. This is ClinVar\'s submitted classification, not a clinical report.')
  return lines.join('\n')
}

export function apply(ctx) {
  client = ctx.medref.client
  ctx.effect(() => ctx.medref.registerFragment({
    plugin: 'clinvar-lookup', path: fileURLToPath(new URL('./server/clinvar_lookup.py', import.meta.url)),
  }))
  ctx.tools.register(defineTool({
    name: 'clinvar_lookup',
    description: 'Look up a germline variant or a gene in ClinVar (NCBI), the public archive of ' +
      'submitted variant classifications: one row per GRCh38 variation with the aggregate clinical ' +
      'significance, the review status behind it, the conditions the submitters named, the ' +
      'VariationID/dbSNP id and the cytogenetic location. Use it when a question turns on a ' +
      'specific variant (is this c./p. change pathogenic, benign or uncertain?) or on which ' +
      'conditions a gene\'s pathogenic variants cause. Pass a gene symbol (HFE), a variant (c.845G>A, ' +
      'p.Cys282Tyr), or a condition; combine gene and variant to narrow. This is a variant archive, ' +
      'not a gene-disease discovery source: for "which gene causes this disease" use ' +
      'search_medical_references (source orphanet, statpearls) first. The answer states the review ' +
      'status, because one submitter\'s classification and an expert-panel classification are not ' +
      'the same evidence; a VUS or a conflicting classification is not a diagnosis.',
    parameters: {
      gene: { type: 'string', description: 'HGNC gene symbol, e.g. HFE, TMPRSS6, BRCA1' },
      variant: { type: 'string', description: 'an HGVS coding or protein change, e.g. c.845G>A or p.Cys282Tyr; a substring match' },
      condition: { type: 'string', description: 'a condition or phenotype name to find the genes whose pathogenic variants cause it' },
      significance: { type: 'string', description: 'optional filter: pathogenic, benign, uncertain' },
      limit: { type: 'number', description: 'number of variants (1-100, default 20)' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      return clinvarText(await call('/clinvar', {
        gene: args.gene || '', variant: args.variant || '', condition: args.condition || '',
        significance: args.significance || '', limit: args.limit || 20,
      }, exec))
    },
  }))
}
