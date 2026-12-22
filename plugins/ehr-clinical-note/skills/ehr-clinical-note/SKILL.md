---
name: ehr-clinical-note
description: "For a clinical note, assessment or plan written into a patient's record after a chart review, when the task gives you the record (FHIR/EHR data: problems, medicines, labs, notes, vitals, procedures) and asks for notes, orders or a plan: how to read the deliverables, retrieve and reconcile the record, compute from its own values, place the orders, write one section per deliverable, and check it. Only when there is a record to read; a note drafted from a short case or a conversation is a chat reply (use patient-clinical-question-reply). Not for an exam question."
---

# Clinical note from the record

Use this when the deliverable is a clinical note, assessment or plan written into a patient's record after a chart review — a consultation response, a follow-up assessment, a discharge or handover note — and the task gives you that record to read. It is not for an exam question, and a note written from a short case or a conversation with no record is a chat reply, not a chart review (use `patient-clinical-question-reply`).

Work the steps in order; open a step's file when you reach it.

1. Read the task's numbered deliverables and the exact output file before touching the record. `01-deliverables.md`
2. Retrieve the whole record and reconcile it: demographics, problems, medicines, allergies, labs with units and reference ranges, vitals, notes, procedures and imaging, each with its date. `02-retrieve.md`
3. Make each decision on the record's own values. Compute an interval, a score or a trend from the dates and numbers in the record; do not estimate one. `03-decide.md`
4. Place the orders, referrals, messages and appointments the plan needs, with the patient and practitioner references the record gives. `04-orders.md`
5. Write the note with one section per deliverable: the decision, the values behind it, the plan and the follow-up. `05-note.md`
6. Check the note against the task's list and the record before you finish: every element, every value, every order, the exact filename. `06-check.md`
