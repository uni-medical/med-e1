# eGFR (CKD-EPI 2021, creatinine, race-free)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "egfr_ckd_epi_2021"`.

| Input | Meaning |
|---|---|
| `creatinine_mg_dl` | serum creatinine, mg/dL |
| `creatinine_umol_l` | serum creatinine, micromol/L (alternative to mg/dL) |
| `age_years` | years |
| `female` | 1 for female, 0 for male |

**Formula.** eGFR = 142 x min(Scr/k,1)^a x max(Scr/k,1)^-1.200 x 0.9938^age x 1.012 (if female); k = 0.7 (female) or 0.9 (male); a = -0.241 (female) or -0.302 (male)

**Source.** Inker LA, Eneanya ND, Coresh J, et al. New creatinine- and cystatin C-based equations to estimate GFR without race. N Engl J Med. 2021;385:1737-1749.

The computation is `egfr_ckd_epi_2021.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
