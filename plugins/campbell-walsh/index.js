/**
 * campbell-walsh: Campbell Walsh Wein Urology, 13th edition (Elsevier), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'campbell-walsh'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'campbell-walsh',
    sha256: 'e003a2329228ae64a6c3f410809368854a15429782cb78b9036809627acbc686',
    size: 13393920,
    file: fileURLToPath(new URL('./campbell-walsh.sqlite', import.meta.url)),
  }))
}
