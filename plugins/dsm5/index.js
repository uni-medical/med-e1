/**
 * dsm5: Diagnostic and Statistical Manual of Mental Disorders, Fifth Edition, Text Revision (DSM-5-TR), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'dsm5'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'dsm5',
    sha256: 'ec993c36a4cc383be693183fbb1a6ef325a347c6b3b096abaf6b10cf210a2fe2',
    size: 4845568,
    file: fileURLToPath(new URL('./dsm5.sqlite', import.meta.url)),
  }))
}
