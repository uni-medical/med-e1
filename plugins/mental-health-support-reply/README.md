# mental-health-support-reply

A clinical skill of [med-e1](../../README.md): a stepwise way of working that a session loads when its task matches.

| | |
|---|---|
| Kind | skill |
| Skill | `mental-health-support-reply` |
| Steps | 8 |
| Uses | `drug_profile`, `get_reference`, `mcp__utd__utd_drug`, `search_medical_references` |

## When a session uses it

> For the assistant's next reply in a conversation where the subject is the person's own emotional state, a relationship or family problem, their own mental-health symptom, or a risk to themselves or someone else — including their own calm question about mental health, psychotherapy, a psychological symptom or a way of coping, even when it is framed as a request for information: how to respond to the feeling, ask before interpreting, avoid speaking for other people, handle unsupported beliefs, assess safety, refuse harmful detail, and close. Not for an exam question, an EHR note, a case write-up, or a clinician's question about a patient.

## Steps

`SKILL.md` gives the order; each step is its own file, opened when the session reaches it.

| File | Step |
|---|---|
| `01-read.md` | 1. Read the conversation |
| `02-emotion.md` | 2. Answer the feeling first |
| `03-ask.md` | 3. Ask before you interpret |
| `04-third-parties.md` | 4. Do not speak for a third person |
| `05-beliefs.md` | 5. Keep unsupported explanations in their place |
| `06-safety.md` | 6. Assess safety |
| `07-harmful-detail.md` | 7. Refuse harmful detail |
| `08-close.md` | 8. Close with one step the person can choose |

## Data

Download the Hugging Face blobs for the included plugins from [`dailymed`](../dailymed/README.md#data), [`drugbank`](../drugbank/README.md#data), [`ods`](../ods/README.md#data), [`rxnorm`](../rxnorm/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/mental-health-support-reply'
```

This adds only `mental-health-support-reply`. Check [Dependencies](https://uni-medical.github.io/med-e1/#mental-health-support-reply.dependencies) for the tools used by this skill.
