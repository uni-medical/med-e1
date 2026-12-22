/**
 * acgme: ACGME Common Program Requirements (Accreditation Council for Graduate Medical Education), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'acgme'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'acgme',
    sha256: '41065392dba48dd959962bc660e894a85cb883f505d1be578d16c4458338e3ec',
    size: 208896,
    file: fileURLToPath(new URL('./acgme.sqlite', import.meta.url)),
  }))
}
