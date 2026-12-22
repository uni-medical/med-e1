/**
 * criteria: Published clinical criteria and definitions (AGS Beers 2023, STOPP/START v3, NEWS2, Sepsis-3, Surviving Sepsis Campaign 2026, Duke-ISCVID 2023, Jones 2015, Berlin 2012, Fourth Universal Definition of MI, WHO Essential Medicines List), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'criteria'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'criteria',
    sha256: '162bd7935531bdf8dea416f06226d54e2c31a9c3ffe407555dec26de6c7f912b',
    size: 1486848,
    file: fileURLToPath(new URL('./criteria.sqlite', import.meta.url)),
  }))
}
