# BUN to creatinine ratio

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "bun_creatinine_ratio"`.

| Input | Meaning |
|---|---|
| `bun_mg_dl` | BUN, mg/dL |
| `creatinine_mg_dl` | serum creatinine, mg/dL |

**Formula.** BUN:creatinine ratio = BUN (mg/dL) / creatinine (mg/dL)

**Source.** Arithmetic definition; a ratio above about 20:1 suggests a prerenal cause, but the value depends on the clinical setting (see a nephrology reference).

The computation is `bun_creatinine_ratio.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
