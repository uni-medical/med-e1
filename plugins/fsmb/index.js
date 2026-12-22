/**
 * fsmb: FSMB Public Policy Compendium and adopted policy documents (Federation of State Medical Boards), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'fsmb'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'fsmb',
    sha256: 'ee06e741435cd5919c1642b3c714950b77373f43706dbe48c40742670998011b',
    size: 1855488,
    file: fileURLToPath(new URL('./fsmb.sqlite', import.meta.url)),
  }))
}
