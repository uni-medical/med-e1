/**
 * aaos: AAOS (American Academy of Orthopaedic Surgeons) clinical practice guidelines and appropriate use criteria, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'aaos'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'aaos',
    sha256: '39a611ebe452363c44c9a8e1ad9336cc78880b2b2932d698f7859988904a7c28',
    size: 11771904,
    file: fileURLToPath(new URL('./aaos.sqlite', import.meta.url)),
  }))
}
