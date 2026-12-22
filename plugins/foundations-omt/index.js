/**
 * foundations-omt: Foundations of Osteopathic Medicine, 4th edition (Seffinger, AOA/Wolters Kluwer), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'foundations-omt'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'foundations-omt',
    sha256: '5c8f5b40918af2343079351a3d015378146a959bedb6d2ec5d101440ff9cfe31',
    size: 9613312,
    file: fileURLToPath(new URL('./foundations-omt.sqlite', import.meta.url)),
  }))
}
