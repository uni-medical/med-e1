/**
 * mdcalc: MDCalc clinical calculators and diagnostic criteria (MDCalc), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference, medical_calculator.
 */
import { fileURLToPath } from 'node:url'

export const name = 'mdcalc'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'mdcalc',
    sha256: '7a11cb7a646cae4dfa41af35dc7d849b38b221340e2ec84cead5116fbed7c55d',
    size: 5885952,
    file: fileURLToPath(new URL('./mdcalc.sqlite', import.meta.url)),
  }))
}
