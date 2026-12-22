/**
 * jawetz: Jawetz, Melnick & Adelberg's Medical Microbiology, 29th edition (McGraw Hill), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'jawetz'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'jawetz',
    sha256: '967484ee450ecd9462f59a29fb29ea1ffab33b23abd552c4dae51ee41a7c6a9e',
    size: 4362240,
    file: fileURLToPath(new URL('./jawetz.sqlite', import.meta.url)),
  }))
}
