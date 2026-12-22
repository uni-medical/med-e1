# 4. Place the orders the plan needs

A plan that is only described in the note is not carried out. When the task asks you to order, refer, schedule or message, use the create tools and make the action match the plan.

- **Use the patient and practitioner references the record gives** (`Patient/<MRN>`, `Practitioner/<id>`). The same identifiers in every order and message.
- **One action per decision.** A referral needs a `ServiceRequest` with the right urgency (routine, urgent, stat), a reason and a note. A medicine needs a `MedicationRequest` with the drug, dose, route, frequency and duration the monographs support. A follow-up needs an `Appointment` or a `ServiceRequest` with the date and interval the plan states.
- **The order's text carries the reasoning** the receiving service needs: the finding, the question being asked, and what has already been done. A one-word reason is not enough.
- **Do not place an order the plan does not support**, and do not leave an order the plan states unplaced. The two failures look different in the record and both fail the task.
- **Check the response.** A created resource has an id; if the create tool rejects an argument, read the error and send the form it declares. Do not repeat the same call unchanged.
- **Message the right team** when the task asks for coordination: the message names the patient, the finding, the request and the clinician it is addressed to.
- *AAMC Core EPAs (2014), EPA 4 (enter and discuss orders and prescriptions), p. 31: orders are safe, indicated, and communicated; WHO Guide to Good Prescribing (1994), steps 4-6 (start the treatment, give instructions and warnings, monitor), pp. 20-21.*
