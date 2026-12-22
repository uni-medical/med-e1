/**
 * cdc-tb: CDC tuberculosis guidelines (MMWR and CDC web pages), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'cdc-tb'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'cdc-tb',
    sha256: 'b588397dbaced03a9034d5da93cf0deb9bc89d15579f7ad203e2d107d010a86c',
    size: 2469888,
    file: fileURLToPath(new URL('./cdc-tb.sqlite', import.meta.url)),
  }))
}
