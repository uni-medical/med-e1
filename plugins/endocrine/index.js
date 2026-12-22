/**
 * endocrine: Endocrine Society clinical practice guidelines (JCEM), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'endocrine'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'endocrine',
    sha256: '6e31dea73b96cc83fdcf3101ca8f4ff344b356da91fa1f8e82c6dd28df3e8b08',
    size: 4771840,
    file: fileURLToPath(new URL('./endocrine.sqlite', import.meta.url)),
  }))
}
