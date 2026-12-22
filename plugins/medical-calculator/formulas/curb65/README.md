# CURB-65 for community-acquired pneumonia

Use `"formula": "curb65"` with [`medical_calculator`](../../README.md) to score an adult with community-acquired pneumonia at hospital presentation. Each of the five criteria adds one point. Use the score alongside [clinical judgment](https://www.nice.org.uk/guidance/NG250/chapter/recommendations).

| Criterion | Inputs | One point when |
| --- | --- | --- |
| Confusion | `confusion` | New confusion is present (`1` for yes, `0` for no) |
| Urea | `urea_mmol_l` or `bun_mg_dl` | Urea > 7 mmol/L |
| Respiratory rate | `respiratory_rate` | ≥ 30 breaths/min |
| Blood pressure | `systolic_bp` and `diastolic_bp` | Systolic < 90 or diastolic ≤ 60 mmHg |
| Age | `age_years` | ≥ 65 years |

## A pending lab result

In the [fictional example](../../README.md#curb-65-with-a-pending-lab-result), age 72 and a respiratory rate of 32/min each add one point. Blood pressure is 112/68 mmHg and there is no new confusion.

- **BUN pending** · Omit the urea and BUN fields. The calculator returns `curb65_score: 2`, `score_is_lower_bound: true`, `missing_inputs: ["urea_mmol_l"]` and `possible_score_range: [2, 3]`.
- **BUN available** · Supply `bun_mg_dl: 28`. The [conversion](https://www.labcorp.com/test-menu/resources/si-unit-conversion-table) gives 28 ÷ 2.8 = 10 mmol/L of urea. That adds one point for a total of **3**. If the lab already reports urea in mmol/L, use `urea_mmol_l` instead.

[Replay both calls](https://uni-medical.github.io/med-e1/#medical-calculator.navigator) · [Read the implementation](curb65.py) · [Lim et al., *Thorax* (2003)](https://pubmed.ncbi.nlm.nih.gov/12728155/)
