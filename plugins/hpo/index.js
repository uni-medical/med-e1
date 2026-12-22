/**
 * hpo: Human Phenotype Ontology (The Jackson Laboratory / Monarch Initiative), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'hpo'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'hpo',
    sha256: 'a9df0eb58cd0d38f7ec6f7adbe7f8541bdaf85709549bd13b5c792103a21cb00',
    size: 11988992,
    file: fileURLToPath(new URL('./hpo.sqlite', import.meta.url)),
  }))
}
