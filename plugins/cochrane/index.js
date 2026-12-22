/**
 * cochrane: Cochrane Database of Systematic Reviews (Cochrane Library, Wiley), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'cochrane'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'cochrane',
    sha256: '8b976409d09f32f7965606a02859728478fde6b54caa718f49128cfaa3853489',
    size: 82849792,
    file: fileURLToPath(new URL('./cochrane.sqlite', import.meta.url)),
  }))
}
