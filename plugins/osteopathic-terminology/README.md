# osteopathic-terminology

The `osteopathic_terminology` tool of [med-e1](../../README.md): read the AACOM Glossary of Osteopathic Terminology.

| | |
|---|---|
| Kind | tool |
| Tool | `osteopathic_terminology` |
| Needs | `medref`, `aacom-glossary` |
| Code | `index.js` (the tool and the text the model reads), `server/osteopathic_terminology.py` (its route in the medref service) |

## What the model sees

The tool's description, as a session receives it:

> Read the AACOM Glossary of Osteopathic Terminology (Third Edition, 2017), the standard nomenclature for somatic dysfunction, spinal and sacral notation, cranial strain patterns, Fryette type I/II motion, and named OMT techniques (muscle energy, counterstrain, HVLA, myofascial release, BLT, Still, cranial). Use it on an osteopathic item to read the exact definition and findings of the dysfunction or technique before mapping the stem into notation; it returns the term, its definition, the glossary page, and the passages of Savarese OMT Review and Foundations of Osteopathic Medicine that state the motion rule or technique positioning for the same term (each with its edition and page). An item that names an organ or a body region rather than a glossary term ("pancreas", "viscerosomatic level of the stomach", "Chapman point") is answered from those textbooks' own tables, whose row carries the anterior and posterior point or the spinal level; read that row. A query is a term or a few words ("sacral torsion", "left on right", "vertical strain", "cranial flexion", "Fryette type II", "muscle energy", "Chapman pancreas"). Omit the query to list terms. The glossary is the nomenclature standard; the textbooks state the technique, and neither overrides the other on its own subject.

Parameters:

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "a term or a few words, e.g. \"sacral torsion\", \"left on right\", \"vertical strain\", \"cranial flexion\", \"Fryette type II\"; omit to list terms"
    },
    "limit": {
      "type": "number",
      "description": "number of entries (1-15, default 6)"
    }
  }
}
```

## Data

This installation needs no Hugging Face blob.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/osteopathic-terminology'
```

This adds only `osteopathic-terminology`. Check [Dependencies](https://uni-medical.github.io/med-e1/#osteopathic-terminology.dependencies) for the services and tools it uses.
