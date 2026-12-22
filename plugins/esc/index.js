/**
 * esc: European Society of Cardiology (ESC) clinical practice guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'esc'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'esc',
    sha256: '5dc9a833cefdb13a1ea5d41a9cf6cf5430580501e1b717a923d9f86ada54a9f7',
    size: 14802944,
    file: fileURLToPath(new URL('./esc.sqlite', import.meta.url)),
  }))
}
