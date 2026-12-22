# Serum anion gap

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "anion_gap"`.

| Input | Meaning |
|---|---|
| `sodium` | mmol/L |
| `chloride` | mmol/L |
| `bicarbonate` | mmol/L |

**Formula.** Anion gap = Na - (Cl + HCO3)

**Source.** Arithmetic definition; the reference interval is laboratory-specific (commonly about 8-12 mmol/L without potassium).

The computation is `anion_gap.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
