/**
 * idsa: IDSA clinical practice guidelines (Infectious Diseases Society of America), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'idsa'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'idsa',
    sha256: '0baeb4121607296eaf46daf9481c54a3e976151089e7869012aec22279b5f5f9',
    size: 26411008,
    file: fileURLToPath(new URL('./idsa.sqlite', import.meta.url)),
  }))
}
