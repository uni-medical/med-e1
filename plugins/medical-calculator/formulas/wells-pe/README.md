# Wells score for pulmonary embolism

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "wells_pe"`.

| Input | Meaning |
|---|---|
| `clinical_signs_dvt` | 0/1 |
| `pe_most_likely` | 0/1 |
| `heart_rate_over_100` | 0/1 |
| `immobilization_surgery` | 0/1 |
| `previous_dvt_pe` | 0/1 |
| `hemoptysis` | 0/1 |
| `malignancy` | 0/1 |

**Formula.** Clinical signs of DVT 3; PE most likely 3; HR > 100 1.5; immobilization/surgery 1.5; previous DVT/PE 1.5; hemoptysis 1; malignancy 1

**Source.** Wells PS, Anderson DR, Rodger M, et al. Excluding pulmonary embolism at the bedside without diagnostic imaging. Ann Intern Med. 2001;135:98-107.

The computation is `wells_pe.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
