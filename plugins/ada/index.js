/**
 * ada: American Diabetes Association (ADA) Standards of Care in Diabetes, American Thyroid Association (ATA) and American Association of Clinical Endocrinology (AACE) guidelines, a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'ada'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'ada',
    sha256: '737ad4c6378b95a805f698d48b71a3e9559aad4c4f70e70b5605982a0965ecbb',
    size: 11456512,
    file: fileURLToPath(new URL('./ada.sqlite', import.meta.url)),
  }))
}
