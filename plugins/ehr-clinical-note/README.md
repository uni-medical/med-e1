# ehr-clinical-note

A clinical skill of [med-e1](../../README.md): a stepwise way of working that a session loads when its task matches.

| | |
|---|---|
| Kind | skill |
| Skill | `ehr-clinical-note` |
| Steps | 6 |
| Uses | `drug_profile`, `get_reference`, `loinc_lookup`, `mcp__utd__utd_calculator`, `medical_calculator`, `search_medical_references` |

## When a session uses it

> For a clinical note, assessment or plan written into a patient's record after a chart review, when the task gives you the record (FHIR/EHR data: problems, medicines, labs, notes, vitals, procedures) and asks for notes, orders or a plan: how to read the deliverables, retrieve and reconcile the record, compute from its own values, place the orders, write one section per deliverable, and check it. Only when there is a record to read; a note drafted from a short case or a conversation is a chat reply (use patient-clinical-question-reply). Not for an exam question.

## Steps

`SKILL.md` gives the order; each step is its own file, opened when the session reaches it.

| File | Step |
|---|---|
| `01-deliverables.md` | 1. Read the deliverables first |
| `02-retrieve.md` | 2. Retrieve and reconcile the record |
| `03-decide.md` | 3. Decide from the record's own values |
| `04-orders.md` | 4. Place the orders the plan needs |
| `05-note.md` | 5. Write the note |
| `06-check.md` | 6. Check it before you finish |

## Data

Download the Hugging Face blobs for the included plugins from [`dailymed`](../dailymed/README.md#data), [`drugbank`](../drugbank/README.md#data), [`loinc`](../loinc/README.md#data), [`ods`](../ods/README.md#data), [`rxnorm`](../rxnorm/README.md#data).
For additional scores, download the optional blob from [`mdcalc`](../mdcalc/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/ehr-clinical-note'
```

This adds only `ehr-clinical-note`. Check [Dependencies](https://uni-medical.github.io/med-e1/#ehr-clinical-note.dependencies) for the tools used by this skill.
