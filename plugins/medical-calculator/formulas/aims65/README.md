# AIMS65 score (upper GI bleeding mortality)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "aims65"`.

| Input | Meaning |
|---|---|
| `albumin_g_dl` | g/dL |
| `inr` | INR |
| `altered_mentation` | 0/1 |
| `systolic_bp` | mm Hg |
| `age_years` | years |

**Formula.** One point each: albumin < 3 g/dL, INR > 1.5, altered mental status, SBP < 90 mm Hg, age > 65; total 0-5

**Source.** Saltzman JR, Tabak YP, Hyett BH, et al. A simple risk score accurately predicts in-hospital mortality, length of stay, and cost in acute upper GI bleeding. Gastrointest Endosc. 2011;74:1215-1221. A score >= 2 marks higher risk; the disposition follows the current GI bleeding guideline.

The computation is `aims65.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
