/**
 * nccn: NCCN Clinical Practice Guidelines in Oncology (National Comprehensive Cancer Network), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'nccn'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'nccn',
    sha256: '50ec0fa9c783f55ffcc08705d5caa8a5ced9a2f1ce82b232fe3180edf78e8386',
    size: 34938880,
    file: fileURLToPath(new URL('./nccn.sqlite', import.meta.url)),
  }))
}
