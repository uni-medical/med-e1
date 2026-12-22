# PERC rule (pulmonary embolism rule-out criteria)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "perc"`.

| Input | Meaning |
|---|---|
| `age_50_or_older` | 0/1 |
| `heart_rate_100_or_more` | 0/1 |
| `oxygen_saturation_below_95` | 0/1 |
| `hemoptysis` | 0/1 |
| `estrogen_use` | 0/1 |
| `prior_dvt_pe` | 0/1 |
| `unilateral_leg_swelling` | 0/1 |
| `surgery_trauma_4wk` | 0/1 |

**Formula.** One point per criterion: age >= 50, HR >= 100, SpO2 < 95%, hemoptysis, estrogen use, prior DVT/PE, unilateral leg swelling, surgery/trauma within 4 weeks. 0 points = PERC negative

**Source.** Kline JA, Mitchell AM, Kabrhel C, et al. Clinical criteria to prevent unnecessary diagnostic testing in emergency department patients with suspected pulmonary embolism. J Thromb Haemost. 2004;2:1244-1250. PERC applies only when the clinician has already judged the pre-test probability low; it is not a screening test for every patient.

The computation is `perc.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
