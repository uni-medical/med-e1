/**
 * statpearls: StatPearls [Internet] (StatPearls Publishing; NCBI Bookshelf), a source of med-e1.
 *
 * Registers its pack (merged into the full-text index) and its code with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through search_medical_references, get_reference, pubmed_search.
 */
import { fileURLToPath } from 'node:url'

export const name = 'statpearls'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'statpearls',
    sha256: '17b67846b7c0f167a8524d1c47cedd92c37ab286bf3fe213d50d08d75d245476',
    size: 271237120,
    file: fileURLToPath(new URL('./statpearls.sqlite', import.meta.url)),
    fragment: fileURLToPath(new URL('./server/statpearls.py', import.meta.url)),
  }))
}
