/**
 * europepmc: Europe PMC, a source of med-e1.
 *
 * Registers its access code with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through pubmed_search.
 */
import { fileURLToPath } from 'node:url'

export const name = 'europepmc'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'europepmc',
    fragment: fileURLToPath(new URL('./server/europepmc.py', import.meta.url)),
  }))
}
