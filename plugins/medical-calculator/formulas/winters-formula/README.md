# Winter's formula (expected PaCO2 in metabolic acidosis)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "winters_formula"`.

| Input | Meaning |
|---|---|
| `bicarbonate` | HCO3, mmol/L |

**Formula.** Expected PaCO2 = 1.5 x HCO3 + 8 (range +/- 2)

**Source.** Winters RW, Engel K, Dell RB. Acid-Base Physiology in Medicine. 1967; the formula as stated in standard acid-base reviews.

The computation is `winters_formula.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
