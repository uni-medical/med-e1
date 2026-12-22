# Light's criteria (pleural fluid exudate)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "lights_criteria"`.

| Input | Meaning |
|---|---|
| `pleural_protein_g_dl` | g/dL |
| `serum_protein_g_dl` | g/dL |
| `pleural_ldh_u_l` | U/L |
| `serum_ldh_u_l` | U/L |
| `upper_limit_ldh_u_l` | the laboratory upper limit of normal for LDH, U/L |

**Formula.** Exudate if pleural/serum protein > 0.5, or pleural/serum LDH > 0.6, or pleural LDH > 2/3 of the serum upper limit of normal

**Source.** Light RW, Macgregor MI, Luchsinger PC, Ball WC Jr. Pleural effusions: the diagnostic separation of transudates and exudates. Ann Intern Med. 1972;77:507-513.

The computation is `lights_criteria.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
