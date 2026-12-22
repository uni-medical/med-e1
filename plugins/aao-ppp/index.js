/**
 * aao-ppp: AAO (American Academy of Ophthalmology) Preferred Practice Patterns, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'aao-ppp'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'aao-ppp',
    sha256: 'c2632717f6ffc1fe820fcc8c294d4622fac13ec4c2ae9b69805e4a3157898ed4',
    size: 4583424,
    file: fileURLToPath(new URL('./aao-ppp.sqlite', import.meta.url)),
  }))
}
