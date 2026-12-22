# Wells score for deep vein thrombosis

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "wells_dvt"`.

| Input | Meaning |
|---|---|
| `active_cancer` | 0/1 |
| `paralysis_paresis_recent_immobilization` | 0/1 |
| `bedridden_recent_surgery` | 0/1 |
| `deep_vein_tenderness` | 0/1 |
| `entire_leg_swollen` | 0/1 |
| `calf_swelling` | 0/1 |
| `pitting_edema` | 0/1 |
| `collateral_superficial_veins` | 0/1 |
| `previous_dvt` | 0/1 |
| `alternative_diagnosis` | 0/1 (-2 points) |

**Formula.** One point per clinical item; alternative diagnosis at least as likely = -2; total -2 to 9

**Source.** Wells PS, Anderson DR, Bormanis J, et al. Value of assessment of pretest probability of deep-vein thrombosis in clinical management. Lancet. 1997;350:1795-1798.

The computation is `wells_dvt.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
