/**
 * guyton: Guyton and Hall Textbook of Medical Physiology, 15th edition (Hall & Hall, Elsevier), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'guyton'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'guyton',
    sha256: '9cfe6d74c6e40617fce5e30c281911c93dbf835e7c23b3e90bf2a5e16798a74a',
    size: 6209536,
    file: fileURLToPath(new URL('./guyton.sqlite', import.meta.url)),
  }))
}
