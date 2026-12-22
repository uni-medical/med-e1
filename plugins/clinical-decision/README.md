# clinical-decision

A clinical skill of [med-e1](../../README.md): a stepwise way of working that a session loads when its task matches.

| | |
|---|---|
| Kind | skill |
| Skill | `clinical-decision` |
| Steps | 6 |
| Uses | `drug_profile`, `mcp__utd__utd_check_interactions`, `mcp__utd__utd_drug`, `mcp__utd__utd_read`, `mcp__utd__utd_renal_dose`, `mcp__utd__utd_search`, `search_medical_references` |

## When a session uses it

> For choosing the next step for one patient — which diagnostic test, which treatment, whether to treat, observe, admit or refer now — when the task describes a patient (from a record or a case) and asks for the most appropriate decision: how to frame the decision, use pretest probability, find the current recommendation, fit it to this patient's age, comorbidity, medicines and preferences, check the drug or procedure specifics, and choose the least invasive effective option. It covers the decision itself, including the decision behind an order or a note; `ehr-clinical-note` covers the record and the note it is written into, and `patient-clinical-question-reply` the reply to a person.

## Steps

`SKILL.md` gives the order; each step is its own file, opened when the session reaches it.

| File | Step |
|---|---|
| `01-frame.md` | 1. Frame the decision |
| `02-test.md` | 2. If the decision is a test |
| `03-recommendation.md` | 3. Find the current recommendation for this patient |
| `04-fit.md` | 4. Fit the option to this patient |
| `05-specifics.md` | 5. Check the specifics of the chosen option |
| `06-decide.md` | 6. Decide, and say why |

## Data

Download the Hugging Face blobs for the included plugins from [`dailymed`](../dailymed/README.md#data), [`drugbank`](../drugbank/README.md#data), [`ods`](../ods/README.md#data), [`rxnorm`](../rxnorm/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/clinical-decision'
```

This adds only `clinical-decision`. Check [Dependencies](https://uni-medical.github.io/med-e1/#clinical-decision.dependencies) for the tools used by this skill.
