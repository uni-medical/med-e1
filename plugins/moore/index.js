/**
 * moore: Moore's Clinically Oriented Anatomy, 10th edition (Wolters Kluwer), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'moore'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'moore',
    sha256: 'c61460ee315bae9d5f7241b196abe9ec9011a2c762e6f865efbdde642adf0c37',
    size: 4395008,
    file: fileURLToPath(new URL('./moore.sqlite', import.meta.url)),
  }))
}
