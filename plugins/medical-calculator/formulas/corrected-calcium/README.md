# Calcium corrected for albumin

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "corrected_calcium"`.

| Input | Meaning |
|---|---|
| `calcium_mg_dl` | measured total calcium, mg/dL |
| `albumin_g_dl` | serum albumin, g/dL |

**Formula.** Corrected Ca (mg/dL) = measured Ca + 0.8 x (4.0 - albumin (g/dL))

**Source.** Payne RB, Little AJ, Williams RB, Milner JR. Interpretation of serum calcium in patients with abnormal serum proteins. Br Med J. 1973;4:643-646.

The computation is `corrected_calcium.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
