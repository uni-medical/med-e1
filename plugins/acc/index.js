/**
 * acc: ACC/AHA clinical practice guidelines 2022-2026 (American College of Cardiology), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'acc'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'acc',
    sha256: '77d4ad44ee3cef93563d1e70b64d470a305a1a68a63efb946fa505745bd54e17',
    size: 6819840,
    file: fileURLToPath(new URL('./acc.sqlite', import.meta.url)),
  }))
}
