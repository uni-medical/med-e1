# Child-Pugh score

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "child_pugh"`.

| Input | Meaning |
|---|---|
| `bilirubin_mg_dl` | mg/dL |
| `albumin_g_dl` | g/dL |
| `inr` | INR |
| `ascites` | 0 none, 1 mild, 2 moderate-severe |
| `encephalopathy` | 0 none, 1 grade 1-2, 2 grade 3-4 |

**Formula.** Bilirubin <2/2-3/>3; albumin >3.5/2.8-3.5/<2.8; INR <1.7/1.7-2.3/>2.3; ascites none/mild/moderate-severe; encephalopathy none/grade 1-2/grade 3-4; each 1-3 points, total 5-15

**Source.** Child CG, Turcotte JG. Surgery and portal hypertension. 1964; Pugh RN, Murray-Lyon IM, Dawson JL, et al. Transection of the oesophagus for bleeding oesophageal varices. Br J Surg. 1973;60:646-649.

The computation is `child_pugh.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
