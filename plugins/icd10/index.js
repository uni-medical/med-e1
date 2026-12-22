/**
 * icd10: ICD-10-CM code descriptions (Centers for Medicare & Medicaid Services), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'icd10'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'icd10',
    sha256: '5d8d015fb4e58ad1cd28ec604018dd4eb1d0ebcb845ab36569a23ef0e036142a',
    size: 24113152,
    file: fileURLToPath(new URL('./icd10.sqlite', import.meta.url)),
  }))
}
