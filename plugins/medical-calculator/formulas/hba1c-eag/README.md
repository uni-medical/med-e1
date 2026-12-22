# Estimated average glucose from HbA1c (ADAG)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "hba1c_eag"`.

| Input | Meaning |
|---|---|
| `hba1c_percent` | HbA1c, % |

**Formula.** eAG (mg/dL) = 28.7 x HbA1c - 46.7

**Source.** Nathan DM, Kuenen J, Borg R, et al. Translating the A1C assay into estimated average glucose values. Diabetes Care. 2008;31:1473-1478.

The computation is `hba1c_eag.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
