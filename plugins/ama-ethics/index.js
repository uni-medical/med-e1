/**
 * ama-ethics: AMA Code of Medical Ethics (American Medical Association), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'ama-ethics'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'ama-ethics',
    sha256: '07fe29ebcffcb18e6541c03273422100ae87dcfd56eb214212aabee0910be6bf',
    size: 655360,
    file: fileURLToPath(new URL('./ama-ethics.sqlite', import.meta.url)),
  }))
}
