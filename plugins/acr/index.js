/**
 * acr: American College of Rheumatology (ACR) clinical practice guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'acr'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'acr',
    sha256: '78972b92e6b0a58992c6cf604932da61aa7db04326d59cf65c15b6d4535052ea',
    size: 32686080,
    file: fileURLToPath(new URL('./acr.sqlite', import.meta.url)),
  }))
}
