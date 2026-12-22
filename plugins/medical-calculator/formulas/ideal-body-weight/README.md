# Ideal body weight (Devine)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "ideal_body_weight"`.

| Input | Meaning |
|---|---|
| `height_cm` | cm |
| `male` | 1 for male, 0 for female |

**Formula.** Men: 50 kg + 2.3 kg per inch over 5 ft; women: 45.5 kg + 2.3 kg per inch over 5 ft

**Source.** Devine BJ. Gentamicin therapy. Drug Intell Clin Pharm. 1974;8:650-655.

The computation is `ideal_body_weight.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
