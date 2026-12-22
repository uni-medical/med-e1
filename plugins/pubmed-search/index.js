/**
 * pubmed-search: the `pubmed_search` tool of med-e1.
 *
 * Search the biomedical literature live: PubMed first, then Europe PMC; open full text when asked.  The tool's answer comes from the medref service (the `medref` plugin), which serves this
 * tool's route with the Python part in server/; the text the model reads is formatted here.
 */
import { fileURLToPath } from 'node:url'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'pubmed-search'
export const inject = ['tools', 'medref']

let client = null
const call = (...args) => client.call(...args)

function pubmedText(d) {
  if (!d.articles?.length) {
    return `PubMed returned no record for ${JSON.stringify(d.query)}.` +
      (d.note ? ` ${d.note}` : '')
  }
  const lines = [`${d.source || 'PubMed'}: ${d.articles.length} article(s) for ${JSON.stringify(d.query)} (retrieved ${d.retrieved}):`]
  if (d.article_type) {
    lines.push('', `Limited to PubMed article type: ${d.article_type}. A guideline or consensus statement is the source for a recommendation; a review or RCT is evidence, not a recommendation.`)
  }
  if (d.broadened) {
    if (d.how === 'as an exact phrase') {
      lines.push('', `The query as asked returned no record; it was searched as the exact phrase ${JSON.stringify(d.query)} ` +
        '(StatPearls chapters are titled for their subject, so a short phrase finds them).')
    } else {
      lines.push('', `The query as asked returned no record; the search was broadened to ${JSON.stringify(d.query_used)}. ` +
        'Narrow it yourself only if the broadened result misses the topic.')
    }
  }
  d.articles.forEach((a, i) => {
    lines.push('', `[${i + 1}] ${a.title}`)
    if (a.kind === 'book chapter') {
      const ids = []
      if (a.nbk) ids.push(a.nbk)
      if (a.pmid) ids.push('PMID ' + a.pmid)
      lines.push(`    ${a.book || a.journal} ${a.year || ''} — book chapter (NCBI Bookshelf)` +
        `${ids.length ? ', ' + ids.join(', ') : ''}`)
    } else {
      const ids = []
      if (a.pmid) ids.push('PMID ' + a.pmid)
      if (a.pmcid) ids.push(a.pmcid)
      lines.push(`    ${a.journal} ${a.year}${ids.length ? '; ' + ids.join('; ') : ''}`)
    }
    if (a.authors?.length) lines.push(`    ${a.authors.join(', ')}${a.authors.length >= 6 ? ', et al.' : ''}`)
    if (a.indexed_chapter) lines.push(`    indexed full chapter (no archive wait): ${a.indexed_chapter}`)
    if (a.abstract) lines.push(`    abstract: ${a.abstract}`)
    if (a.chapter_passage?.length) {
      lines.push(`    full chapter text (${a.chapter_license || 'CC BY 4.0'}; last updated ${a.chapter_updated}); ` +
        `read from the Internet Archive capture of ${a.chapter_capture} of ${a.chapter_url}`)
      for (const p of a.chapter_passage) lines.push(`    [${p.section}] ${p.text}`)
    }
    if (a.full_text?.length) {
      lines.push(`    open-access full text, read from ${a.full_text_origin || 'PubMed Central'} ` +
        `(${a.full_text_license || 'see the article'}): ${a.full_text_url}`)
      if (a.full_text_matched === false) {
        lines.push('    no paragraph carried the query words; the opening paragraphs are shown instead')
      }
      for (const p of a.full_text) lines.push(`    [${p.section}] ${p.text}`)
    }
    if (a.url) lines.push(`    ${a.url}`)
    const readId = a.nbk ? 'NBK' + a.nbk.replace(/^NBK/, '') : (a.pmid ? 'pmid:' + a.pmid : (a.pmcid || ''))
    if (readId) lines.push(`    read this record again by id: ${readId}`)
  })
  lines.push('', d.note || ('Abstracts and, with full_text=true, the matching passages of the open-access ' +
    'full text. Check the study design and the population whenever the decision depends on the result.'))
  return lines.join('\n')
}

export function apply(ctx) {
  client = ctx.medref.client
  ctx.effect(() => ctx.medref.registerFragment({
    plugin: 'pubmed-search', path: fileURLToPath(new URL('./server/pubmed_search.py', import.meta.url)),
  }))
  ctx.tools.register(defineTool({
    name: 'pubmed_search',
    description: 'Search the biomedical literature live: PubMed (U.S. National Library of Medicine) first, and ' +
      'Europe PMC (the open index that mirrors PubMed and adds preprints and open full texts) when PubMed has ' +
      'no record under any form of the query or its E-utilities fail with a server error. Returns journal articles and book chapters ' +
      '(e.g. StatPearls on NCBI Bookshelf) with title, journal, year, authors, PMID and abstract; ' +
      'set full_text=true to also read the paragraphs of the open-access full text that match ' +
      'the query (PubMed Central, then Europe PMC for an article NCBI serves without a body). If the query as asked returns nothing, the tool broadens it automatically and says which ' +
      'query was used. set books_only=true to search only the StatPearls book chapters (it restricts the ' +
      'search to the textbook and ranks the chapter whose title carries the query first), so keep that ' +
      'query to 2-4 content words: a 2-4 word ' +
      'books_only query is tried as an exact phrase first, so name the subject or the procedure; the first ' +
      'chapter\'s matching full-text passage is included, and get_reference with its NBK id returns the ' +
      'whole chapter (and prints `indexed full chapter: statpearls:article-…` when that chapter is ' +
      'in the offline index, which returns at once). Use it for a trial ' +
      'result, a published association, a diagnostic or management detail, a definition or mechanism, or the ' +
      'evidence behind a recommendation that the offline reference text does not settle.',
    parameters: {
      query: { type: 'string', required: true, description: 'literature query terms (PubMed, then Europe PMC); a trial name or a clinical question (never the task question)' },
      max_results: { type: 'number', description: '1-10, default 5' },
      years: { type: 'string', description: 'optional publication-year range, e.g. "2015-2026"' },
      full_text: { type: 'boolean', description: 'default false; true also fetches the matching passages of the open-access full text (PubMed Central, then Europe PMC; slower, a few extra requests)' },
      books_only: { type: 'boolean', description: 'default false; true searches only the StatPearls textbook chapters (NCBI Bookshelf), which give the definition, mechanism or examination framework of a topic; keep the query to 2-4 content words (it is tried as an exact phrase first, so name the subject or procedure)' },
      article_type: { type: 'string', description: 'optional PubMed article type: guideline, review, systematic-review, meta-analysis, rct. Use guideline to find the current specialty-society recommendation behind a management question; use review or meta-analysis for the evidence behind a claim. Cannot be combined with books_only.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      return pubmedText(await call('/pubmed', {
        query: args.query, max_results: args.max_results || 5, years: args.years || '',
        full_text: args.full_text === true, books_only: args.books_only === true,
        article_type: args.article_type || '',
      }, exec, 150000))
    },
  }))
}
