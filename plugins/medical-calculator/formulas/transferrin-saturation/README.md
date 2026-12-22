# Transferrin saturation

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "transferrin_saturation"`.

| Input | Meaning |
|---|---|
| `iron_ug_dl` | serum iron, ug/dL |
| `tibc_ug_dl` | TIBC, ug/dL |

**Formula.** Transferrin saturation (%) = serum iron / TIBC x 100

**Source.** Arithmetic definition used in the evaluation of iron status (see a hematology reference for the interpretation with ferritin).

The computation is `transferrin_saturation.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
