# get-reference

The `get_reference` tool of [med-e1](../../README.md): read a document found by the search, or a PubMed record, section by section.

| | |
|---|---|
| Kind | tool |
| Tool | `get_reference` |
| Needs | `medref`, pubmed (for PubMed, PMC and Bookshelf ids) |
| Code | `index.js` (the tool and the text the model reads), `server/get_reference.py` (its route in the medref service) |

## What the model sees

The tool's description, as a session receives it:

> Read a document found with search_medical_references, or a PubMed record by its id: pass a hit id (a `statpearls:article-…` id is a full StatPearls chapter in the index), a PMID as `pmid:12345678`, a PMC id (`PMC1234567`), or a StatPearls chapter as `NBK532913` (all ids are printed by pubmed_search). For a journal article it returns the abstract and, when the article is open access, its full-text passages (read from PubMed Central or Europe PMC; without a section filter the opening paragraphs), so a record with no abstract is still readable. For an NBK id it returns the full StatPearls chapter text (definition, epidemiology, history and physical, evaluation, treatment/management, differential, prognosis), not just the abstract; use it on any clinical topic to read the review the examination questions follow. Returns the document metadata (source, version/date, licence) and its sections, optionally only the sections matching a filter (for example "treatment", "evaluation", "indications", "dosage", "Table 4", "p. 30", "out-of-office"). When no heading matches the filter it returns the passages of the document that contain its words, so a PDF guideline page with no real heading is still readable; a match deep inside a long table or page group is shown as the passage around the match, not as the start of the section, and the note says so. For an ICD-10-CM code, pass `icd10:M17` for the three-character category (the whole category, with every code in it) or `icd10:M171` / `icd10:M17.1` for one code's own section; a code that is not billable says so. For an acr-ac hit, read the "— recommendation" section for the procedures rated 7-9 and the "— procedures" section for the full rating table of that variant. An id that is a source and a year (`aha:2021`) lists that source's documents of that year with their ids; a numeric id typed one digit wrong returns the nearest numbers, and a page reference is read from the page group that covers it. A page path typed from the source's site (a URL-shaped id ending in the document's name) is resolved to the indexed document with the same last path segment when there is exactly one; a chapter id with the right chapter number and a guessed title (goodman:28-Drugs-of-Abuse) is read from the one indexed chapter of that source with that number. Use it before relying on a snippet.

Parameters:

```json
{
  "type": "object",
  "properties": {
    "id": {
      "type": "string",
      "description": "a search hit id, or a PubMed record: pmid:12345678, NBK532913, PMC1234567, or the bare 8-digit PMID"
    },
    "section": {
      "type": "string",
      "description": "only sections whose heading or text contains this text; a miss returns the best-matching passages"
    },
    "max_chars": {
      "type": "number",
      "description": "maximum characters returned (default 60000)"
    }
  },
  "required": [
    "id"
  ]
}
```

## Data

For indexed documents, download the Hugging Face blob linked on each selected source page,
for example [`medlineplus`](../medlineplus/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/get-reference'
```

This adds only `get-reference`. Check [Dependencies](https://uni-medical.github.io/med-e1/#get-reference.dependencies) for the services and tools it uses.
