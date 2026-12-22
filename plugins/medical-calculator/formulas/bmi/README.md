# Body mass index

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "bmi"`.

| Input | Meaning |
|---|---|
| `height_cm` | cm |
| `weight_kg` | kg |

**Formula.** BMI = weight (kg) / height (m)^2

**Source.** WHO. Body mass index (BMI). WHO European Region, fact sheet.

The computation is `bmi.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
