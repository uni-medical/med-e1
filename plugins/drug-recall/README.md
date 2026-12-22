# drug-recall

The `drug_recall` tool of [med-e1](../../README.md): the FDA's enforcement records (recalls, withdrawals, safety alerts) for a product.

| | |
|---|---|
| Kind | tool |
| Tool | `drug_recall` |
| Needs | `medref`, `openfda` |
| Code | `index.js` (the tool and the text the model reads), `server/drug_recall.py` (its route in the medref service) |

## What the model sees

The tool's description, as a session receives it:

> Check the FDA's enforcement records (recalls, market withdrawals, safety alerts) for a drug, supplement, herbal product or other named product: the product description, the reason for the recall, its Class I/II/III classification, status, report date, recalling firm, distribution and recall number, newest first. Use it when a person names a product you cannot identify, asks whether a medicine or supplement has been recalled or is safe to take, or describes a supplement that may contain an undeclared drug; also use it after drug_profile says no monograph or label matches, since a tainted product is identified by its enforcement record, not by a monograph. The source is openFDA (U.S. Government work, public domain), live at call time; a miss is stated plainly, and no record is not evidence that a product is safe.

Parameters:

```json
{
  "type": "object",
  "properties": {
    "name": {
      "type": "string",
      "description": "a product, brand, generic or firm name to search the FDA enforcement records for"
    },
    "limit": {
      "type": "number",
      "description": "number of records to return, 1-20 (default 6)"
    }
  },
  "required": [
    "name"
  ]
}
```

## Data

This installation needs no Hugging Face blob.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/drug-recall'
```

This adds only `drug-recall`. Check [Dependencies](https://uni-medical.github.io/med-e1/#drug-recall.dependencies) for the services and tools it uses.
