/**
 * loinc: LOINC (Logical Observation Identifiers Names and Codes), Regenstrief Institute, a source of med-e1.
 *
 * Registers its database and its code with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through loinc_lookup.
 */
import { fileURLToPath } from 'node:url'

export const name = 'loinc'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'loinc',
    sha256: '34f568a2f65539ab671433a499977494ef30c56b53f6e5a9900dc5b4ef75dba9',
    size: 154144768,
    file: fileURLToPath(new URL('./loinc.sqlite', import.meta.url)),
    env: 'MEDREF_LOINC',
    fragment: fileURLToPath(new URL('./server/loinc.py', import.meta.url)),
  }))
}
