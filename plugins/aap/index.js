/**
 * aap: American Academy of Pediatrics (AAP) clinical practice guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'aap'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'aap',
    sha256: '91516784109150c3e3c7f4a2b7f9b6117368da91213431e071f3b83c8cabe03a',
    size: 2772992,
    file: fileURLToPath(new URL('./aap.sqlite', import.meta.url)),
  }))
}
