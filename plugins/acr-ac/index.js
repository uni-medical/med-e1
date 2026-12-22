/**
 * acr-ac: ACR Appropriateness Criteria (American College of Radiology), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'acr-ac'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'acr-ac',
    sha256: 'b77c3c149ecb0c95c369e9984184bb327995d75bfc65e83d28b39eb1c2c4dd08',
    size: 4501504,
    file: fileURLToPath(new URL('./acr-ac.sqlite', import.meta.url)),
  }))
}
