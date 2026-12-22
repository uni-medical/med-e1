---
name: patient-clinical-question-reply
description: "For a reply to a person who asks a clinical question (symptoms, diagnosis, investigations, treatment, a medicine, a report, a score), including a clinician asking about a patient: how to answer every ask, put red flags first, ground each claim in a source, check every medicine, and write it for the reader. Not for an exam question, an EHR note, or a conversation whose subject is the person's own mental health, emotional support or risk (use mental-health-support-reply for that, even when the question is factual)."
---

# Patient-facing clinical question reply

Use this when the deliverable is the assistant's reply to a person who asks a clinical question — about symptoms, a possible diagnosis, which investigations to do, a treatment, a medicine, a report, a score or a dose — and the conversation is not mainly about the person's own emotional state, a relationship or a risk. It is not for a multiple-choice exam item, an EHR note, or a conversation whose subject is mainly the person's own emotional support or mental health (use `mental-health-support-reply` for that, even when the question is factual).

Work the steps in order; open a step's file when you reach it.

1. Read the question and separate the asks: what the person wants decided, what is known about the patient, and what is missing. Do not fill a gap with an invented fact. `01-read.md`
2. Answer every ask, in the order asked. If investigations and treatment are both asked, both are in the reply. `02-answer.md`
3. Put the red flags and the "seek care now" filter first when the symptoms could be urgent; then the routine plan. `03-red-flags.md`
4. Ground each clinical claim in a source: a guideline for management, a monograph for a drug, the interaction checker for a combination, a published formula for a score. Say the source and its date. `04-sources.md`
5. Check every medicine before recommending it: interactions, contraindications, renal/hepatic and age adjustment, and the dose. `05-medicines.md`
6. Write for the reader: their language, plain words, one message; state what is uncertain and the next step. `06-write.md`

The reply goes out as it stands. A claim the sources do not support does not go in, and neither does a test or a treatment the question did not ask for.
