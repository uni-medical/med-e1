/**
 * pubmed: PubMed, U.S. National Library of Medicine, with PubMed Central full text and the NCBI Bookshelf, a source of med-e1.
 *
 * Registers its access code with the medref service (the `medref` plugin), which
 * fetches a missing pack from the med-e1 dataset and checks its sha256.  Reached through pubmed_search, get_reference.
 */
import { fileURLToPath } from 'node:url'

export const name = 'pubmed'
export const inject = ['medref']

export function apply(ctx) {
  ctx.effect(() => ctx.medref.registerSource({
    id: 'pubmed',
    fragment: fileURLToPath(new URL('./server/pubmed.py', import.meta.url)),
  }))
}
