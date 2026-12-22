/**
 * aacom-glossary: AACOM Glossary of Osteopathic Terminology (Third Edition, 2017), a source of med-e1.
 *
 * Registers its access code with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through osteopathic_terminology.
 */
import { fileURLToPath } from 'node:url'

export const name = 'aacom-glossary'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'aacom-glossary',
    fragment: fileURLToPath(new URL('./server/aacom_glossary.py', import.meta.url)),
  }))
}
