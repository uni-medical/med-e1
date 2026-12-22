/**
 * acg: ACG (American College of Gastroenterology) and AASLD (American Association for the Study of Liver Diseases) clinical guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'acg'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'acg',
    sha256: '85e308c53395c5e0acc406c58e69805eefc43539cf7a1506a77584e550ed27b2',
    size: 14786560,
    file: fileURLToPath(new URL('./acg.sqlite', import.meta.url)),
  }))
}
