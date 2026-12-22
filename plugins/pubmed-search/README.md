# pubmed-search

The `pubmed_search` tool of [med-e1](../../README.md): search the biomedical literature live: PubMed first, then Europe PMC; open full text when asked.

| | |
|---|---|
| Kind | tool |
| Tool | `pubmed_search` |
| Needs | `medref`, `pubmed`, `europepmc`, `statpearls` |
| Code | `index.js` (the tool and the text the model reads), `server/pubmed_search.py` (its route in the medref service) |

## What the model sees

The tool's description, as a session receives it:

> Search the biomedical literature live: PubMed (U.S. National Library of Medicine) first, and Europe PMC (the open index that mirrors PubMed and adds preprints and open full texts) when PubMed has no record under any form of the query or its E-utilities fail with a server error. Returns journal articles and book chapters (e.g. StatPearls on NCBI Bookshelf) with title, journal, year, authors, PMID and abstract; set full_text=true to also read the paragraphs of the open-access full text that match the query (PubMed Central, then Europe PMC for an article NCBI serves without a body). If the query as asked returns nothing, the tool broadens it automatically and says which query was used. set books_only=true to search only the StatPearls book chapters (it restricts the search to the textbook and ranks the chapter whose title carries the query first), so keep that query to 2-4 content words: a 2-4 word books_only query is tried as an exact phrase first, so name the subject or the procedure; the first chapter's matching full-text passage is included, and get_reference with its NBK id returns the whole chapter (and prints `indexed full chapter: statpearls:article-…` when that chapter is in the offline index, which returns at once). Use it for a trial result, a published association, a diagnostic or management detail, a definition or mechanism, or the evidence behind a recommendation that the offline reference text does not settle.

Parameters:

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "literature query terms (PubMed, then Europe PMC); a trial name or a clinical question (never the task question)"
    },
    "max_results": {
      "type": "number",
      "description": "1-10, default 5"
    },
    "years": {
      "type": "string",
      "description": "optional publication-year range, e.g. \"2015-2026\""
    },
    "full_text": {
      "type": "boolean",
      "description": "default false; true also fetches the matching passages of the open-access full text (PubMed Central, then Europe PMC; slower, a few extra requests)"
    },
    "books_only": {
      "type": "boolean",
      "description": "default false; true searches only the StatPearls textbook chapters (NCBI Bookshelf), which give the definition, mechanism or examination framework of a topic; keep the query to 2-4 content words (it is tried as an exact phrase first, so name the subject or procedure)"
    },
    "article_type": {
      "type": "string",
      "description": "optional PubMed article type: guideline, review, systematic-review, meta-analysis, rct. Use guideline to find the current specialty-society recommendation behind a management question; use review or meta-analysis for the evidence behind a claim. Cannot be combined with books_only."
    }
  },
  "required": [
    "query"
  ]
}
```

## Data

Download the Hugging Face blobs for the included plugins from [`statpearls`](../statpearls/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/pubmed-search'
```

This adds only `pubmed-search`. Check [Dependencies](https://uni-medical.github.io/med-e1/#pubmed-search.dependencies) for the services and tools it uses.
