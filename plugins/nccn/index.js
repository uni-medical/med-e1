/**
 * nccn: NCCN Clinical Practice Guidelines in Oncology (National Comprehensive Cancer Network), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'nccn'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'nccn',
    sha256: '80db4d69c9018076c3287042aa039bab91332e9a614e84279ab852da132f3933',
    size: 31285248,
    file: fileURLToPath(new URL('./nccn.sqlite', import.meta.url)),
  }))
}
