/**
 * aan: American Academy of Neurology (AAN) clinical practice guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'aan'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'aan',
    sha256: '5632345e2bf78c120948979be7951a1014732138c222dc77b687bbe2bd3f24a6',
    size: 7684096,
    file: fileURLToPath(new URL('./aan.sqlite', import.meta.url)),
  }))
}
