/**
 * robbins: Robbins & Cotran Pathologic Basis of Disease, 11th edition (Elsevier), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'robbins'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'robbins',
    sha256: 'fc87f37cf4df7ce21c4faab370cf5ee3517dafccb63043d67e2ca163e46a1d20',
    size: 7884800,
    file: fileURLToPath(new URL('./robbins.sqlite', import.meta.url)),
  }))
}
