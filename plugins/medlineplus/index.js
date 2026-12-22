/**
 * medlineplus: MedlinePlus health topics (U.S. National Library of Medicine), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'medlineplus'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'medlineplus',
    sha256: 'dada8b5e881c60f61dd52bef4083f1e766788a59acab58baeb1e9b7c34a6cb21',
    size: 6664192,
    file: fileURLToPath(new URL('./medlineplus.sqlite', import.meta.url)),
  }))
}
