# 2. Retrieve and reconcile the record

A note is only as good as the record it is built from. Retrieve before you decide, and retrieve the whole thing.

- **Demographics and identity** — the patient reference/MRN, age, sex, weight, BMI. Every order and note uses the same identifier the record uses.
- **Problem list** — active and resolved conditions, with onset where given. The problem list is the frame of the assessment.
- **Medicines** — current and recent orders, dose, route, start and stop dates, and who prescribed them. Check for duplicates and for drugs that treat a condition the problem list does not name.
- **Allergies and intolerances** — what the reaction was, not just the label. An antibiotic choice turns on it.
- **Labs and vitals** — the value, its unit, its reference range and its date. A value without its unit or its date is not a value. Pull the trend, not only the latest.
- **Notes** — the admission, consultation, discharge and telephone notes. They carry the history, the plan and the follow-up that the structured fields drop, and they often state the interval or the target the task's rubric wants.
- **Procedures and imaging** — the report's own findings and measurements, and the date of the study.
- **Social and family history** — alcohol, tobacco, occupation, living situation, when the task turns on them.

## Read pages that are complete

The record's retrieval tools cap what one answer shows: the answer is cut at 10,000 characters, the `[OUTPUT TRUNCATED …]` notice sits at the cut, and the `total`/`pages` fields come after it and are not visible. An unfiltered call on a patient with a long history is therefore **not** a reading of the record — the entries that carry the value you need are cut off. A truncated page is not evidence that the item is absent.

- **Narrow by the parameter the tool itself declares until the answer is complete.** The answer is cut at 10,000 characters, and the cut falls in the middle of the list; `count` and `page_limit` change the page the tool requests, not the part of the answer that survives the cut. The filter names differ by resource, so read the tool's own schema before the call: a condition search has `clinical_status`, `category`, `code` (ICD-10) and `onset_date`, and no `date`; a laboratory, vital-sign, social-history or clinical-note search has `code` (LOINC) and `date`; a procedure search has `date` and `category` but no `code`; a medication-order search has `status`, `authoredon`, `date` and `category` but no `code`; a service-request search has `code`, `category`, `authored`, `status` and `intent`. Use a filter that splits the resource into answers that fit (active vs resolved conditions, one note type, one analyte, one date window) and read each one complete. A parameter the schema does not list is rejected with a TypeError: do not send `code` to a procedure or medication search, or `date` to a condition search.
- **A filter is a code, not a prefix, and a date bound is one bound per call.** A laboratory search takes a LOINC code (`loinc_lookup`) and a condition or service-request search matches the code it stores exactly; a category code does not match the full code with its subcode — pass the full code and subcode, or read the entries and take the code from one you can see. A `date` (or `authoredon`/`authored`) parameter takes one bound (`ge2022-01-01` or `le2022-02-01`); two bounds in one call are rejected, so call twice or move one bound.
- **Resolve the name first, and take the record's own code.** Resolve the name with `loinc_lookup` (laboratory) or `drug_profile` (drug) and pass the code it returns; a guessed code comes back empty while the value is in the record. When the resolved code returns nothing although the test was done, the record stores another code for the same analyte — a newer LOINC "Measurement" (TRIAL) term, an older code or a local one: `loinc_lookup` lists the other codes for the component, and a narrow date window shows the record's own display name and code to search with.
- **Widen before you conclude an absence.** When a filter returns nothing, remove the date bound, then the category, and read the display names: a local code, an old code or a synonym will not match the one you guessed. Say "not found" only after the resource has been read in complete answers and through every filter that can separate it. When no filter separates a tail (an undated, uncoded list longer than the cut), the note says which part could not be read rather than calling the item absent.
- **Medicines are not only the active list.** Read stopped and completed orders too: a drug stopped at the encounter still explains the presentation, and a drug started years earlier is still relevant. The same for conditions (resolved ones) and for orders (the study that was already done).
- **A study can be filed under more than one resource.** Imaging and investigations appear as Procedure, DiagnosticReport, ServiceRequest or a document note; search each before concluding that no imaging was done.
- **Write the evidence table as you go** — one line per item: resource, the record's own name for it, its value, its unit, its date. The note's numbers and dates come from this table, not from the conversation or from memory.

## Reconcile what you find

- When two sources disagree (a note's date vs the observation's date, a medicine list vs a note), say so in the note and use the primary record for the value.
- Do not repeat a number from memory after reading it. Copy it from the record and keep its unit.
- If a required item is absent from the record, say it is absent. Do not infer a value to complete the picture.
- *AAMC Core EPAs (2014), EPA 2, p. 24 (gathers pertinent information from the patient's record and past history, using all the available data), and EPA 5, p. 37 (filter, organize and prioritize information; verify the authenticity and origin of what is recorded); Improving Diagnosis in Health Care (NAM, 2015), the diagnostic process as information gathering, integration and interpretation, p. 69.*
