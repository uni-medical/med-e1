---
name: clinical-decision
description: "For choosing the next step for one patient — which diagnostic test, which treatment, whether to treat, observe, admit or refer now — when the task describes a patient (from a record or a case) and asks for the most appropriate decision: how to frame the decision, use pretest probability, find the current recommendation, fit it to this patient's age, comorbidity, medicines and preferences, check the drug or procedure specifics, and choose the least invasive effective option. It covers the decision itself, including the decision behind an order or a note; `ehr-clinical-note` covers the record and the note it is written into, and `patient-clinical-question-reply` the reply to a person."
---

# Choosing the next step for one patient

Use this when the deliverable is a decision about one patient: which test, which treatment, whether to treat now or observe, and how urgently. The decision is made from the patient's own findings and the field's current recommendation for a patient like this one — not from what is usual, and not from memory. When the decision is written into a patient's record, `ehr-clinical-note` governs the record and the note; this skill governs the decision itself.

Work the steps in order; open a step's file when you reach it.

1. Frame the decision: the patient's problem, the working diagnosis, the dangerous alternative, the goal, and the findings that bear on it. If a time-critical diagnosis is possible, the urgent action comes first. `01-frame.md`
2. If the decision is a test, name the diagnosis it is meant to move and the probability of it before the test, and say what a positive or negative result would change. `02-test.md`
3. Find the current recommendation for this patient: the point-of-care summary first, then the specialty society guideline, then the textbook; read the recommendation itself, its population, its strength and its date. `03-recommendation.md`
4. Fit it to this patient: age, sex and pregnancy, renal and hepatic function, comorbidity, allergies, other medicines, prior treatment and its response, and what matters to the patient. `04-fit.md`
5. Check the specifics of the option you choose: for a drug, dose, route, frequency, duration, contraindications, interactions and monitoring; for a procedure, its indication, contraindication and alternatives. `05-specifics.md`
6. Choose the least invasive effective option that fits, say why it is the best next step, and say what would change it. `06-decide.md`

The facts of the field come from the environment's tools; this skill does not state a threshold, a dose or a recommendation. If the decision turns on a value, a criterion or a recommendation, read it from the source before you use it.
