# Mean arterial pressure

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "mean_arterial_pressure"`.

| Input | Meaning |
|---|---|
| `systolic` | mm Hg |
| `diastolic` | mm Hg |

**Formula.** MAP = (SBP + 2 x DBP) / 3

**Source.** Arithmetic definition.

The computation is `mean_arterial_pressure.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
