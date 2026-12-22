/**
 * openfda: openFDA, U.S. Food and Drug Administration, a source of med-e1.
 *
 * Registers its access code with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through drug_profile, drug_recall.
 */
import { fileURLToPath } from 'node:url'

export const name = 'openfda'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'openfda',
    fragment: fileURLToPath(new URL('./server/openfda.py', import.meta.url)),
  }))
}
