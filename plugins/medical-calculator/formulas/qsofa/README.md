# qSOFA (sepsis risk at the bedside)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "qsofa"`.

| Input | Meaning |
|---|---|
| `respiratory_rate` | breaths/min |
| `altered_mentation` | 0/1 |
| `systolic_bp` | mm Hg |

**Formula.** One point each: RR >= 22, altered mentation, SBP <= 100; total 0-3

**Source.** Singer M, Deutschman CS, Seymour CW, et al. The Third International Consensus Definitions for Sepsis and Septic Shock (Sepsis-3). JAMA. 2016;315:801-810.

The computation is `qsofa.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
