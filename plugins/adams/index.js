/**
 * adams: Adams and Victor's Principles of Neurology, 12th edition (McGraw Hill), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'adams'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'adams',
    sha256: '71080ee59791712d34582cf65cc658f012a5e868475bca6a7cf9740236abeb5f',
    size: 9617408,
    file: fileURLToPath(new URL('./adams.sqlite', import.meta.url)),
  }))
}
