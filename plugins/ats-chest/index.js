/**
 * ats-chest: ATS (American Thoracic Society) and CHEST (American College of Chest Physicians) pulmonary clinical practice guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'ats-chest'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'ats-chest',
    sha256: '3563c0ee001c0217ba230f264481145022f529b1f1ea962113a5bdee4eaa8583',
    size: 9216000,
    file: fileURLToPath(new URL('./ats-chest.sqlite', import.meta.url)),
  }))
}
