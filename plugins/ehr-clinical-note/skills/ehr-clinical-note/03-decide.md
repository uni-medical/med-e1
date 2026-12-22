# 3. Decide from the record's own values

Each decision the task asks for is made on the values you retrieved, not on the typical patient.

- **Compute the interval from the dates.** The time from a recorded start date to the encounter date is subtracted, counted in months or days, and written as that number — not rounded to "about a year". The same applies to duration of therapy, time since surgery, and follow-up intervals.
- **Compute the score from its published formula**, with the inputs the record gives, and state the inputs. `medical_calculator` and `mcp__utd__utd_calculator` run the published formula; do not do the arithmetic in your head.
- **Apply the criterion that governs the decision** (a diagnostic criterion, an appropriateness rating, a treatment threshold) from its own text: `search_medical_references` with `source: criteria`, or `get_reference` on the guideline's recommendation. Name the criterion and the guideline year in the note.
- **Use the record's stated plan where it exists.** If a specialist note says "repeat DXA in 1 year" or "recheck in 3 months", the note's follow-up is that interval; the record's own plan outranks a general rule of thumb. When you depart from it, say why.
- **State the alternative and the reason it was not chosen.** "Bisphosphonate first-line; denosumab if intolerant" is a decision; a list of every option is not.
- **Keep the facts and the inference apart.** A measured value with its unit and site is a fact; the trend or the severity it implies is the interpretation; the note says which is which.
- *AAMC Core EPAs (2014), EPA 2 (prioritise a differential diagnosis), p. 15, and EPA 3 (recommend and interpret diagnostic tests), p. 25; CanMEDS 2015 Medical Expert, p. 3.*
