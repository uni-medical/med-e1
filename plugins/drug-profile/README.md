# drug-profile

The `drug_profile` tool of [med-e1](../../README.md): what the drug sources say about a drug, safety first: identity, label, monograph sections.

| | |
|---|---|
| Kind | tool |
| Tool | `drug_profile` |
| Needs | `medref`, `rxnorm`, `drugbank`, `dailymed`, `ods`, `openfda` |
| Code | `index.js` (the tool and the text the model reads), `server/drug_profile.py` (its route in the medref service) |

## What the model sees

The tool's description, as a session receives it:

> Look up a drug by generic or brand name and return what the sources say about it: its RxNorm identity (RxCUI and ingredient(s), so a brand or combination product resolves), DrugBank pharmacology, mechanism, targets, class/ATC codes, interactions and toxicity, and the FDA label (indications, dosage, contraindications, warnings, adverse reactions, pregnancy) from DailyMed or, when that label is not in the monthly slice, the live openFDA label. Use before advising a drug, dose, interaction or contraindication, and to check a drug family ("which class is this drug"). A brand name RxNorm has retired is still resolved to its ingredient and marked obsolete in the identity, so a name a person uses outside the US (Brufen) reaches ibuprofen. A name no monograph or label holds returns the nearest RxNorm names and, when the FDA has one, the product's enforcement record (a recall, withdrawal or safety alert, which is how an unapproved or tainted supplement is identified), never a bare error. A supplement, vitamin, mineral or botanical with no monograph or label is answered from its NIH ODS fact sheet (health-professional page first), with its Efficacy, Safety and Updated date, instead of an unrelated FDA label that merely lists the name. Safety is read first: the answer orders the RxNorm identity, the FDA label and then DrugBank, and within a label it puts contraindications, boxed warning, warnings, interactions and adverse reactions before dose and indications. The answer as a whole stays within max_chars; a section cut at that limit says so, and asking again with `focus` reads the rest of that section. The label is looked up under the RxNorm ingredient and the "A and B" form of a combination, so a non-US synonym (diclofenamide) or a brand (Coartem) reaches its label.

Parameters:

```json
{
  "type": "object",
  "properties": {
    "name": {
      "type": "string",
      "description": "generic or brand drug name"
    },
    "focus": {
      "type": "string",
      "description": "optional: indications, dosage, contraindications, warnings, interactions, adverse, pregnancy, pharmacology, class, all"
    },
    "max_chars": {
      "type": "number",
      "description": "maximum characters returned (default 9000)"
    }
  },
  "required": [
    "name"
  ]
}
```

## Data

Download the Hugging Face blobs for the included plugins from [`dailymed`](../dailymed/README.md#data), [`drugbank`](../drugbank/README.md#data), [`ods`](../ods/README.md#data), [`rxnorm`](../rxnorm/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/drug-profile'
```

This adds only `drug-profile`. Check [Dependencies](https://uni-medical.github.io/med-e1/#drug-profile.dependencies) for the services and tools it uses.
