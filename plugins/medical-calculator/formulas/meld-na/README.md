# MELD-Na (liver transplant waitlist mortality)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "meld_na"`.

| Input | Meaning |
|---|---|
| `bilirubin_mg_dl` | total bilirubin, mg/dL (floor 1.0) |
| `inr` | INR (floor 1.0) |
| `creatinine_mg_dl` | mg/dL (floor 1.0, cap 4.0) |
| `sodium` | mmol/L (bounded 125-137) |
| `dialysis` | 1 if dialysis at least twice in the past week |

**Formula.** MELD = 3.78 x ln(bilirubin) + 11.2 x ln(INR) + 9.57 x ln(creatinine) + 6.43; MELD-Na = MELD + 1.32 x (137 - Na) - 0.033 x MELD x (137 - Na)

**Source.** Kim WR, Biggins SW, Kremers WK, et al. Hyponatremia and mortality among patients on the liver-transplant waiting list. N Engl J Med. 2008;359:1018-1026; UNOS/OPTN MELD-Na allocation policy.

The computation is `meld_na.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
