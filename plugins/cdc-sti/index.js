/**
 * cdc-sti: CDC Sexually Transmitted Infections Treatment Guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'cdc-sti'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'cdc-sti',
    sha256: '701a47ec787349c28482f819918c727ef0159b06afbad7cb75152d35b26b31f8',
    size: 2109440,
    file: fileURLToPath(new URL('./cdc-sti.sqlite', import.meta.url)),
  }))
}
