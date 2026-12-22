# Creatinine clearance (Cockcroft-Gault)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "cockcroft_gault"`.

| Input | Meaning |
|---|---|
| `age_years` | years |
| `weight_kg` | kg |
| `creatinine_mg_dl` | serum creatinine, mg/dL |
| `female` | 1 for female, 0 for male |

**Formula.** CrCl = (140 - age) x weight (kg) / (72 x Scr) x 0.85 (if female)

**Source.** Cockcroft DW, Gault MH. Prediction of creatinine clearance from serum creatinine. Nephron. 1976;16:31-41.

The computation is `cockcroft_gault.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
