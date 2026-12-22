/**
 * dailymed: DailyMed FDA drug labels (U.S. National Library of Medicine), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference, drug_profile.
 */
import { fileURLToPath } from 'node:url'

export const name = 'dailymed'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'dailymed',
    sha256: '468b90971106dcb49a09cf8faf3398fb46c5526256f43dd6e58c02a60f6ca531',
    size: 127143936,
    file: fileURLToPath(new URL('./dailymed.sqlite', import.meta.url)),
  }))
}
