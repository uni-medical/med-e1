/**
 * acep: ACEP (American College of Emergency Physicians) clinical policies, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'acep'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'acep',
    sha256: '2687ca95b2b8a549214d3c691d60a7a22899e9effb0f7fd58120463f8e564a00',
    size: 2809856,
    file: fileURLToPath(new URL('./acep.sqlite', import.meta.url)),
  }))
}
