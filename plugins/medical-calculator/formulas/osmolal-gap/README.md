# Osmolal gap

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "osmolal_gap"`.

| Input | Meaning |
|---|---|
| `measured_osmolality` | mOsm/kg |
| `sodium` | mmol/L |
| `glucose_mg_dl` | mg/dL |
| `bun_mg_dl` | mg/dL |

**Formula.** Osmolal gap = measured osmolality - (2 x Na + glucose/18 + BUN/2.8)

**Source.** Arithmetic definition; an elevated gap suggests unmeasured osmoles.

The computation is `osmolal_gap.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
