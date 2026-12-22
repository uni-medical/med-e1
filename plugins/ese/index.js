/**
 * ese: European Society of Endocrinology (ESE) clinical practice guideline on hyponatraemia, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'ese'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'ese',
    sha256: 'bad8275461f1497870040fae0abbcdf6e0ae63a85351976ebfae9cc5fd617f60',
    size: 270336,
    file: fileURLToPath(new URL('./ese.sqlite', import.meta.url)),
  }))
}
