/**
 * katzung: Katzung's Basic & Clinical Pharmacology, 16th edition (McGraw Hill), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'katzung'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'katzung',
    sha256: '2bb21514a23adcf525a118c594139e80fe90e5e9d6530a46c87ee793c94fad6c',
    size: 7176192,
    file: fileURLToPath(new URL('./katzung.sqlite', import.meta.url)),
  }))
}
