# Calculated serum osmolality

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "serum_osmolality"`.

| Input | Meaning |
|---|---|
| `sodium` | mmol/L |
| `glucose_mg_dl` | mg/dL |
| `bun_mg_dl` | BUN, mg/dL |

**Formula.** Osm = 2 x Na + glucose/18 + BUN/2.8

**Source.** Arithmetic definition used by clinical chemistry laboratories; measure osmolality directly when the gap matters.

The computation is `serum_osmolality.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
