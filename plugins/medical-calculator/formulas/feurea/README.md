# Fractional excretion of urea

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "feurea"`.

| Input | Meaning |
|---|---|
| `urine_urea` | mg/dL |
| `plasma_urea` | mg/dL |
| `urine_creatinine` | mg/dL |
| `plasma_creatinine` | mg/dL |

**Formula.** FEUrea = (Uurea x PCr) / (Purea x UCr) x 100

**Source.** Arithmetic definition; used when diuretics make FENa hard to interpret.

The computation is `feurea.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
