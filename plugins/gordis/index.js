/**
 * gordis: Gordis Epidemiology, 7th edition (Celentano & Szklo, Elsevier), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'gordis'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'gordis',
    sha256: 'ab9f5da7095eeae397b238dd395cceb1318374f6424b2312a28d6f9346cde91e',
    size: 1671168,
    file: fileURLToPath(new URL('./gordis.sqlite', import.meta.url)),
  }))
}
