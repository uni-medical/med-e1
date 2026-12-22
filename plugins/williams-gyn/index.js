/**
 * williams-gyn: Williams Gynecology, 4th edition (McGraw Hill), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'williams-gyn'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'williams-gyn',
    sha256: 'ff44c81fc572e6c1f9577d56d164387dcfedd76697089e9d561da64c2de83b26',
    size: 6447104,
    file: fileURLToPath(new URL('./williams-gyn.sqlite', import.meta.url)),
  }))
}
