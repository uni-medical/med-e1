/**
 * pathologyoutlines: PathologyOutlines.com textbook chapters, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'pathologyoutlines'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'pathologyoutlines',
    sha256: 'b08a775fb1a20e743f155a9022cfa4146316f769e5aa9a534d4ca168f94e0de8',
    size: 77103104,
    file: fileURLToPath(new URL('./pathologyoutlines.sqlite', import.meta.url)),
  }))
}
