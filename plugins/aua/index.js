/**
 * aua: American Urological Association (AUA) clinical practice guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'aua'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'aua',
    sha256: 'c73fbf08550041d8a5dde662b24981f5b05dc1b0de155bcf5ac450dfabd4b6f9',
    size: 8175616,
    file: fileURLToPath(new URL('./aua.sqlite', import.meta.url)),
  }))
}
