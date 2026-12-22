/**
 * williams-hem: Williams Hematology, 11th edition (McGraw Hill), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'williams-hem'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'williams-hem',
    sha256: 'b37e6599b277be3c1cc9db44fb9f1a014f675f9f9b4855256188a84a0a1828b3',
    size: 16093184,
    file: fileURLToPath(new URL('./williams-hem.sqlite', import.meta.url)),
  }))
}
