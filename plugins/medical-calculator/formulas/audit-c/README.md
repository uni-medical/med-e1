# AUDIT-C (alcohol use)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "audit_c"`.

| Input | Meaning |
|---|---|
| `frequency` | 0-4 (drinking frequency) |
| `quantity` | 0-4 (typical number of drinks) |
| `binge` | 0-4 (frequency of 6 or more drinks) |

**Formula.** Sum of the three AUDIT-C questions, each scored 0-4; total 0-12

**Source.** Bush K, Kivlahan DR, McDonell MB, et al. The AUDIT alcohol consumption questions (AUDIT-C). Arch Intern Med. 1998;158:1789-1795. A score >= 4 in men or >= 3 in women is a positive screen; the threshold and the next step are in the current screening guideline.

The computation is `audit_c.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
