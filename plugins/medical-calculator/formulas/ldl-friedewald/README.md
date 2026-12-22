# LDL cholesterol (Friedewald)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "ldl_friedewald"`.

| Input | Meaning |
|---|---|
| `total_cholesterol` | mg/dL |
| `hdl` | mg/dL |
| `triglycerides` | mg/dL |

**Formula.** LDL = total cholesterol - HDL - triglycerides/5 (mg/dL)

**Source.** Friedewald WT, Levy RI, Fredrickson DS. Estimation of the concentration of low-density lipoprotein cholesterol in plasma. Clin Chem. 1972;18:499-502.

The computation is `ldl_friedewald.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
