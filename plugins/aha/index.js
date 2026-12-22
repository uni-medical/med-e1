/**
 * aha: American Heart Association (AHA) guidelines and scientific statements, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'aha'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'aha',
    sha256: '37baddd229725476c828e12d4bfa4c4a8803e4bf9c68525fae80b456265c4ef9',
    size: 36368384,
    file: fileURLToPath(new URL('./aha.sqlite', import.meta.url)),
  }))
}
