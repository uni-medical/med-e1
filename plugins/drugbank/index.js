/**
 * drugbank: DrugBank full database (DrugBank), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference, drug_profile.
 */
import { fileURLToPath } from 'node:url'

export const name = 'drugbank'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'drugbank',
    sha256: 'a10d94efe085f30cc8650a1fb209edee9ff2f6669f62190d92ea1ca38addd650',
    size: 109830144,
    file: fileURLToPath(new URL('./drugbank.sqlite', import.meta.url)),
  }))
}
