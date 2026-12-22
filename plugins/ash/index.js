/**
 * ash: ASH (American Society of Hematology) clinical practice guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'ash'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'ash',
    sha256: '69aaf37bfee4fd3c9de9ef825b33c153ecef38bf45d3c8564f06056528d95d02',
    size: 6176768,
    file: fileURLToPath(new URL('./ash.sqlite', import.meta.url)),
  }))
}
