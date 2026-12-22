/**
 * clinvar: ClinVar, NCBI, a source of med-e1.
 *
 * Registers its database and its code with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through clinvar_lookup.
 */
import { fileURLToPath } from 'node:url'

export const name = 'clinvar'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'clinvar',
    sha256: 'e1da6f77e53f9c3bc3be3e0f8521765f0ab585d606a39996fc92c6f5f1a9c403',
    size: 879788032,
    file: fileURLToPath(new URL('./clinvar.sqlite', import.meta.url)),
    env: 'MEDREF_CLINVAR',
    fragment: fileURLToPath(new URL('./server/clinvar.py', import.meta.url)),
  }))
}
