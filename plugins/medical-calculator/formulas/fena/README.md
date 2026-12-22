# Fractional excretion of sodium (FENa)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "fena"`.

| Input | Meaning |
|---|---|
| `urine_sodium` | mmol/L |
| `plasma_sodium` | mmol/L |
| `urine_creatinine` | mg/dL |
| `plasma_creatinine` | mg/dL |

**Formula.** FENa = (UNa x PCr) / (PNa x UCr) x 100

**Source.** Arithmetic definition used in nephrology; see KDIGO AKI guideline for the clinical use and its limits.

The computation is `fena.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
