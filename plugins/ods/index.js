/**
 * ods: NIH Office of Dietary Supplements (ODS), Dietary Supplement Fact Sheets, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) and its code with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference, drug_profile.
 */
import { fileURLToPath } from 'node:url'

export const name = 'ods'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'ods',
    sha256: '0beeb9089e1a3d8ac32c6ba6c737b401de7b3fb439ad3438282075a5b2bd0e3f',
    size: 2318336,
    file: fileURLToPath(new URL('./ods.sqlite', import.meta.url)),
    fragment: fileURLToPath(new URL('./server/ods.py', import.meta.url)),
  }))
}
