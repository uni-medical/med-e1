/**
 * rxnorm: RxNorm, U.S. National Library of Medicine, a source of med-e1.
 *
 * Registers its database and its code with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through drug_profile.
 */
import { fileURLToPath } from 'node:url'

export const name = 'rxnorm'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'rxnorm',
    sha256: 'ee901e864918e93ce27a55789a69178fe640d99045f0d052560f21da4017b4de',
    size: 54681600,
    file: fileURLToPath(new URL('./rxnorm.sqlite', import.meta.url)),
    env: 'MEDREF_RXNORM',
    fragment: fileURLToPath(new URL('./server/rxnorm.py', import.meta.url)),
  }))
}
