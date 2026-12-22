# clinvar-lookup

The `clinvar_lookup` tool of [med-e1](../../README.md): look up the ClinVar classification of a germline variant or a gene.

| | |
|---|---|
| Kind | tool |
| Tool | `clinvar_lookup` |
| Needs | `medref`, `clinvar` |
| Code | `index.js` (the tool and the text the model reads), `server/clinvar_lookup.py` (its route in the medref service) |

## What the model sees

The tool's description, as a session receives it:

> Look up a germline variant or a gene in ClinVar (NCBI), the public archive of submitted variant classifications: one row per GRCh38 variation with the aggregate clinical significance, the review status behind it, the conditions the submitters named, the VariationID/dbSNP id and the cytogenetic location. Use it when a question turns on a specific variant (is this c./p. change pathogenic, benign or uncertain?) or on which conditions a gene's pathogenic variants cause. Pass a gene symbol (HFE), a variant (c.845G>A, p.Cys282Tyr), or a condition; combine gene and variant to narrow. This is a variant archive, not a gene-disease discovery source: for "which gene causes this disease" use search_medical_references (source orphanet, statpearls) first. The answer states the review status, because one submitter's classification and an expert-panel classification are not the same evidence; a VUS or a conflicting classification is not a diagnosis.

Parameters:

```json
{
  "type": "object",
  "properties": {
    "gene": {
      "type": "string",
      "description": "HGNC gene symbol, e.g. HFE, TMPRSS6, BRCA1"
    },
    "variant": {
      "type": "string",
      "description": "an HGVS coding or protein change, e.g. c.845G>A or p.Cys282Tyr; a substring match"
    },
    "condition": {
      "type": "string",
      "description": "a condition or phenotype name to find the genes whose pathogenic variants cause it"
    },
    "significance": {
      "type": "string",
      "description": "optional filter: pathogenic, benign, uncertain"
    },
    "limit": {
      "type": "number",
      "description": "number of variants (1-100, default 20)"
    }
  }
}
```

## Data

Download the Hugging Face blobs for the included plugins from [`clinvar`](../clinvar/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/clinvar-lookup'
```

This adds only `clinvar-lookup`. Check [Dependencies](https://uni-medical.github.io/med-e1/#clinvar-lookup.dependencies) for the services and tools it uses.
