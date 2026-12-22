/**
 * apa: American Psychiatric Association (APA) practice guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'apa'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'apa',
    sha256: '7edb1cbbbedfd1bf736e1b004c989a836038b4428075167c48195c7084beb8b7',
    size: 2166784,
    file: fileURLToPath(new URL('./apa.sqlite', import.meta.url)),
  }))
}
