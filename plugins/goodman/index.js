/**
 * goodman: Goodman & Gilman's The Pharmacological Basis of Therapeutics, 14th edition (McGraw Hill), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'goodman'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'goodman',
    sha256: '4b40519797dfcf6b1e14fd556a535dbd0acc83099b648d99f913b7fddb57933d',
    size: 11780096,
    file: fileURLToPath(new URL('./goodman.sqlite', import.meta.url)),
  }))
}
