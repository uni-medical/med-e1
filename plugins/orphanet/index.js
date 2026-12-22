/**
 * orphanet: Orphanet / Orphadata Science (rare diseases), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'orphanet'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'orphanet',
    sha256: '6e95b41359a4df637fd194e34562297e7b497bfcf098e8d55f6c41159d117494',
    size: 19046400,
    file: fileURLToPath(new URL('./orphanet.sqlite', import.meta.url)),
  }))
}
