# CAGE questionnaire (alcohol use)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "cage"`.

| Input | Meaning |
|---|---|
| `cut_down` | 0/1 |
| `annoyed` | 0/1 |
| `guilty` | 0/1 |
| `eye_opener` | 0/1 |

**Formula.** One point per yes: Cut down, Annoyed, Guilty, Eye-opener; total 0-4

**Source.** Ewing JA. Detecting alcoholism: the CAGE questionnaire. JAMA. 1984;252:1905-1907. A score of 2 or more is a positive screen; it does not measure consumption or severity.

The computation is `cage.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
