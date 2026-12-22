# Sodium corrected for hyperglycemia (Katz)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "corrected_sodium"`.

| Input | Meaning |
|---|---|
| `sodium` | measured Na, mmol/L |
| `glucose_mg_dl` | glucose, mg/dL |

**Formula.** Corrected Na = measured Na + 0.024 x (glucose (mg/dL) - 100)

**Source.** Katz MA. Hyperglycemia-induced hyponatremia: calculation of expected serum sodium depression. N Engl J Med. 1973;289:843-844.

The computation is `corrected_sodium.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
