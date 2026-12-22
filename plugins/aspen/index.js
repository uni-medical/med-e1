/**
 * aspen: ASPEN clinical guidelines and journal articles (American Society for Parenteral and Enteral Nutrition), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'aspen'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'aspen',
    sha256: 'a332688b174715c08b5511012bd71114f8d93d4b21cda412865a7ec1eac3bd56',
    size: 6754304,
    file: fileURLToPath(new URL('./aspen.sqlite', import.meta.url)),
  }))
}
