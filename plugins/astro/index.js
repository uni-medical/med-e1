/**
 * astro: ASTRO clinical practice guidelines and consensus statements (American Society for Radiation Oncology), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'astro'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'astro',
    sha256: 'd3cc1944fb0029462926dd7a1d95a9c19872af1636a43dd2e0f1997271a5de4b',
    size: 4239360,
    file: fileURLToPath(new URL('./astro.sqlite', import.meta.url)),
  }))
}
