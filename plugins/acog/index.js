/**
 * acog: American College of Obstetricians and Gynecologists (ACOG) clinical guidance, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'acog'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'acog',
    sha256: '24b6bbb821eb807faccbd1a35c1bd7a8d2ed82004ac7984a2b4a8bb1e6d766b1',
    size: 12034048,
    file: fileURLToPath(new URL('./acog.sqlite', import.meta.url)),
  }))
}
