/**
 * savarese: Savarese, OMT Review: A Comprehensive Review in Osteopathic Medicine, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'savarese'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'savarese',
    sha256: '80ed165fa5f32cfeb3954d1411c90f623e19589ed942b99ac9b83d61a4201801',
    size: 712704,
    file: fileURLToPath(new URL('./savarese.sqlite', import.meta.url)),
  }))
}
