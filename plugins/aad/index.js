/**
 * aad: AAD (American Academy of Dermatology) clinical practice guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'aad'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'aad',
    sha256: 'f3a8dd0065f024b51e57645c47067389ac646e282c7e03f52068c38287b252b3',
    size: 2818048,
    file: fileURLToPath(new URL('./aad.sqlite', import.meta.url)),
  }))
}
