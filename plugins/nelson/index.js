/**
 * nelson: Nelson Textbook of Pediatrics, 22nd edition (Elsevier), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'nelson'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'nelson',
    sha256: 'b754adc7d27e935e174b9d26de75b9c4382ee9ea9b857d4c6a02d8e9b89498f7',
    size: 21159936,
    file: fileURLToPath(new URL('./nelson.sqlite', import.meta.url)),
  }))
}
