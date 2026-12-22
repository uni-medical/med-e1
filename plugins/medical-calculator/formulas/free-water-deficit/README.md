# Free water deficit (hypernatremia)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "free_water_deficit"`.

| Input | Meaning |
|---|---|
| `weight_kg` | kg |
| `sodium` | serum Na, mmol/L |
| `female` | 1 for female (0.5), 0 for male (0.6) |

**Formula.** Deficit (L) = 0.6 (men) or 0.5 (women) x weight (kg) x (Na/140 - 1)

**Source.** Adrogue HJ, Madias NE. Hypernatremia. N Engl J Med. 2000;342:1493-1499; the same authors' review of hyponatremia (N Engl J Med. 2000;342:1581-1589) gives the total-body-water estimate.

The computation is `free_water_deficit.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
