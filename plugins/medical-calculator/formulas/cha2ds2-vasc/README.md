# CHA2DS2-VASc score

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "cha2ds2_vasc"`.

| Input | Meaning |
|---|---|
| `congestive_heart_failure` | 0/1 |
| `hypertension` | 0/1 |
| `age_75_or_older` | 0/1 |
| `diabetes` | 0/1 |
| `stroke_tia_thromboembolism` | 0/1 |
| `vascular_disease` | 0/1 |
| `age_65_to_74` | 0/1 |
| `female` | 0/1 |

**Formula.** C 1, H 1, A2 (>=75) 2, D 1, S2 2, V 1, A (65-74) 1, Sc 1; total 0-9

**Source.** Lip GYH, Nieuwlaat R, Pisters R, et al. Refining clinical risk stratification for predicting stroke and thromboembolism in atrial fibrillation. Chest. 2010;137:263-272. Use the current ACC/AHA atrial fibrillation guideline for the treatment threshold.

The computation is `cha2ds2_vasc.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
