# loinc-lookup

The `loinc_lookup` tool of [med-e1](../../README.md): resolve a laboratory test to its LOINC code, or a code to its term.

| | |
|---|---|
| Kind | tool |
| Tool | `loinc_lookup` |
| Needs | `medref`, `loinc` |
| Code | `index.js` (the tool and the text the model reads), `server/loinc_lookup.py` (its route in the medref service) |

## What the model sees

The tool's description, as a session receives it:

> Resolve a laboratory test to its LOINC code, or a LOINC code to its term: the code, the six-part name (component, property, time, system, scale, method), the example unit, the status and LOINC's own common-test rank. Use it before an EHR/FHIR Observation search that takes a LOINC `code` (guessing the code returns nothing while the result is in the record), and when a lab result must be read with the code and unit the record uses. The query is the test name, a synonym or an acronym a clinician writes: "parathyroid hormone", "PTH", "ferritin", "transferrin saturation", "HbA1c", "TSH", "basic metabolic panel", "BMP", "ESR"; a name followed by its own initials ("vasoactive intestinal peptide VIP") is read as one concept. LOINC spells many tests differently from the ward (Parathyrin for parathyroid hormone, Iron saturation for transferrin saturation), so read the candidates' system, scale and method and choose the one that matches the specimen and the result (serum vs urine, mass vs moles, a method-specific vs an unspecified term). It returns terminology, not a reference range: the record's own unit and range go with the value. If the ACTIVE code returns nothing from a record although the test was done, the record may carry another code for the same component (a newer LOINC Measurement/TRIAL term, an older code or a local one): the other codes for the component are listed, and a narrow date window shows the record's own code.

Parameters:

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "a test name, synonym or acronym (e.g. parathyroid hormone, PTH, ferritin, transferrin saturation, HbA1c, BMP, ESR), or a LOINC code such as 2731-8"
    },
    "limit": {
      "type": "number",
      "description": "number of candidate terms (1-25, default 8)"
    }
  },
  "required": [
    "query"
  ]
}
```

## Data

Download the Hugging Face blobs for the included plugins from [`loinc`](../loinc/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/loinc-lookup'
```

This adds only `loinc-lookup`. Check [Dependencies](https://uni-medical.github.io/med-e1/#loinc-lookup.dependencies) for the services and tools it uses.
