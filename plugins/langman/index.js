/**
 * langman: Langman's Medical Embryology, 15th edition (Wolters Kluwer), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'langman'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'langman',
    sha256: 'b3240d4cbec9859500f99d35c584e589f7cdb1674220d05b4cf58bfda6945ff3',
    size: 1474560,
    file: fileURLToPath(new URL('./langman.sqlite', import.meta.url)),
  }))
}
