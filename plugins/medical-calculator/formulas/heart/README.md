# HEART score (chest pain)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "heart"`.

| Input | Meaning |
|---|---|
| `history_score` | 0-2 |
| `ecg_score` | 0-2 |
| `age_years` | years |
| `risk_factors` | number of risk factors (0-1 = 0 points, 1-2 = 1, >= 3 = 2) |
| `troponin_score` | 0-2 |

**Formula.** History 0-2, ECG 0-2, Age (<45 = 0, 45-64 = 1, >= 65 = 2), Risk factors (>= 3 = 2, 1-2 = 1, 0 = 0), Troponin 0-2; total 0-10

**Source.** Six AJ, Backus BE, Kelder JC. Chest pain in the emergency room: value of the HEART score. Neth Heart J. 2008;16:191-196. The score stratifies; the disposition follows the current chest-pain guideline for the score band.

The computation is `heart.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
