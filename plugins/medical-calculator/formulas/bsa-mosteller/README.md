# Body surface area (Mosteller)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "bsa_mosteller"`.

| Input | Meaning |
|---|---|
| `height_cm` | cm |
| `weight_kg` | kg |

**Formula.** BSA (m^2) = sqrt(height (cm) x weight (kg) / 3600)

**Source.** Mosteller RD. Simplified calculation of body-surface area. N Engl J Med. 1987;317:1098.

The computation is `bsa_mosteller.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
