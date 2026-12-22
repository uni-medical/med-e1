# Body surface area (Du Bois)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "bsa_dubois"`.

| Input | Meaning |
|---|---|
| `height_cm` | cm |
| `weight_kg` | kg |

**Formula.** BSA (m^2) = 0.007184 x height (cm)^0.725 x weight (kg)^0.425

**Source.** Du Bois D, Du Bois EF. A formula to estimate the approximate surface area if height and weight be known. Arch Intern Med. 1916;17:863-871.

The computation is `bsa_dubois.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
