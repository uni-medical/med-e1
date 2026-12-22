/**
 * cdc-mec: CDC U.S. Medical Eligibility Criteria / Selected Practice Recommendations 2024, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'cdc-mec'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'cdc-mec',
    sha256: '0b974624d93345cd623bcdd921dfd8c20b6404915bf32320f9764813d0b13ed2',
    size: 1486848,
    file: fileURLToPath(new URL('./cdc-mec.sqlite', import.meta.url)),
  }))
}
