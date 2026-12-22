/**
 * merck: Merck Manual, Professional Version (Merck & Co.), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'merck'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'merck',
    sha256: '75cd159d608b21bf7655d00741d8ab5a77dbce68db0b6aa2a3857a065ff6e987',
    size: 42135552,
    file: fileURLToPath(new URL('./merck.sqlite', import.meta.url)),
  }))
}
