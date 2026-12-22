/**
 * neligan: Plastic Surgery, 5th edition (Neligan, Elsevier), six volumes, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'neligan'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'neligan',
    sha256: '4312358e56e9448fa651037c06be1aef85a13b146c570a82c40b0bcc717f0211',
    size: 20221952,
    file: fileURLToPath(new URL('./neligan.sqlite', import.meta.url)),
  }))
}
