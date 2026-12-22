/**
 * joint-commission: The Joint Commission National Patient Safety Goals and Sentinel Event Alerts, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'joint-commission'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'joint-commission',
    sha256: 'c564b44e71802bdddf9ccf0b1caed118a03a26f5f0d19cc4a4bf66e6b7fca86a',
    size: 1269760,
    file: fileURLToPath(new URL('./joint-commission.sqlite', import.meta.url)),
  }))
}
