/**
 * uspstf: U.S. Preventive Services Task Force (USPSTF) recommendations, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'uspstf'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'uspstf',
    sha256: '21c9c098c2dd56e617e0f76d29c36c6794d7c41334036de576d09da1af6932e2',
    size: 303104,
    file: fileURLToPath(new URL('./uspstf.sqlite', import.meta.url)),
  }))
}
