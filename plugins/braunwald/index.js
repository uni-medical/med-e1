/**
 * braunwald: Braunwald's Heart Disease: A Textbook of Cardiovascular Medicine, 13th edition (Elsevier), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'braunwald'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'braunwald',
    sha256: '087a8249193a5f5ef5081b337c9045b1c2ffb7d76a258d99bc65fd2f83f586c3',
    size: 13021184,
    file: fileURLToPath(new URL('./braunwald.sqlite', import.meta.url)),
  }))
}
