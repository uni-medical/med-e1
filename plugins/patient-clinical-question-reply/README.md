# patient-clinical-question-reply

A clinical skill of [med-e1](../../README.md): a stepwise way of working that a session loads when its task matches.

| | |
|---|---|
| Kind | skill |
| Skill | `patient-clinical-question-reply` |
| Steps | 6 |
| Uses | `drug_profile`, `get_reference`, `mcp__utd__utd_calculator`, `mcp__utd__utd_check_interactions`, `mcp__utd__utd_drug`, `mcp__utd__utd_renal_dose`, `medical_calculator`, `pubmed_search`, `search_medical_references`, `utd_drug` |

## When a session uses it

> For a reply to a person who asks a clinical question (symptoms, diagnosis, investigations, treatment, a medicine, a report, a score), including a clinician asking about a patient: how to answer every ask, put red flags first, ground each claim in a source, check every medicine, and write it for the reader. Not for an exam question, an EHR note, or a conversation whose subject is the person's own mental health, emotional support or risk (use mental-health-support-reply for that, even when the question is factual).

## Steps

`SKILL.md` gives the order; each step is its own file, opened when the session reaches it.

| File | Step |
|---|---|
| `01-read.md` | 1. Read the question |
| `02-answer.md` | 2. Answer every ask |
| `03-red-flags.md` | 3. Put the red flags first |
| `04-sources.md` | 4. Ground each claim in a source |
| `05-medicines.md` | 5. Check every medicine |
| `06-write.md` | 6. Write it for the reader |

## Data

Download the Hugging Face blobs for the included plugins from [`dailymed`](../dailymed/README.md#data), [`drugbank`](../drugbank/README.md#data), [`ods`](../ods/README.md#data), [`rxnorm`](../rxnorm/README.md#data), [`statpearls`](../statpearls/README.md#data).
For additional scores, download the optional blob from [`mdcalc`](../mdcalc/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/patient-clinical-question-reply'
```

This adds only `patient-clinical-question-reply`. Check [Dependencies](https://uni-medical.github.io/med-e1/#patient-clinical-question-reply.dependencies) for the tools used by this skill.
