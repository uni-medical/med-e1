/**
 * campbell-ortho: Campbell's Operative Orthopaedics, 14th edition (Elsevier), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'campbell-ortho'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'campbell-ortho',
    sha256: '7c83ba684d83e9be409e5c6db67310af22e0f6e8b87b7504ea2620613a7ec5ec',
    size: 19181568,
    file: fileURLToPath(new URL('./campbell-ortho.sqlite', import.meta.url)),
  }))
}
