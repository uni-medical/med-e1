# HAS-BLED score

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "has_bled"`.

| Input | Meaning |
|---|---|
| `hypertension` | 0/1 |
| `abnormal_renal_function` | 0/1 |
| `abnormal_liver_function` | 0/1 |
| `stroke` | 0/1 |
| `bleeding` | 0/1 |
| `labile_inr` | 0/1 |
| `elderly_over_65` | 0/1 |
| `drugs` | 0/1 |
| `alcohol` | 0/1 |

**Formula.** One point each: hypertension, abnormal renal, abnormal liver, stroke, bleeding, labile INR, age > 65, drugs, alcohol; total 0-9

**Source.** Pisters R, Lane DA, Nieuwlaat R, et al. A novel user-friendly score (HAS-BLED) to assess 1-year risk of major bleeding in atrial fibrillation. Chest. 2010;138:1093-1100.

The computation is `has_bled.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
