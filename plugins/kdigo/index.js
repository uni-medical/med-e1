/**
 * kdigo: KDIGO clinical practice guidelines (Kidney Disease: Improving Global Outcomes), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'kdigo'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'kdigo',
    sha256: 'f0fc220ee3dcebd6e8204769cbd2df66ca195eb80288b46c5fb20d2f50addd41',
    size: 13959168,
    file: fileURLToPath(new URL('./kdigo.sqlite', import.meta.url)),
  }))
}
