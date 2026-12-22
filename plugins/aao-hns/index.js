/**
 * aao-hns: AAO-HNS (American Academy of Otolaryngology-Head and Neck Surgery) clinical practice guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'aao-hns'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'aao-hns',
    sha256: '92399b3d5c0c2025b73f6f180c6e59581f1e117e981b0f6fe6f3305026488144',
    size: 5337088,
    file: fileURLToPath(new URL('./aao-hns.sqlite', import.meta.url)),
  }))
}
