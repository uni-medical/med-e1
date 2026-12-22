/**
 * harrison: Harrison's Principles of Internal Medicine, 22nd edition (McGraw Hill), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'harrison'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'harrison',
    sha256: '62e4919363c3c91e1da634231cb0632dbeec1925c886f3ba5dd8706c365e098f',
    size: 29683712,
    file: fileURLToPath(new URL('./harrison.sqlite', import.meta.url)),
  }))
}
