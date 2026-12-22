# medical-calculator

The `medical_calculator` tool of [med-e1](../../README.md): compute one of 42 published clinical formulas and scores, with the formula text and its source.

| | |
|---|---|
| Kind | tool |
| Tool | `medical_calculator` |
| Needs | [`medref`](../medref/README.md#install) for the built-in formulas. [`mdcalc`](../mdcalc/README.md) is optional for other scores. |
| Code | `index.js` (the tool and the text the model reads), `server/medical_calculator.py` (its route in the medref service) |

## Install

Enable [medref](../medref/README.md#install) once in the same profile. Install the calculator from [Discover](../../README.md#quick-start) or run this command, replacing `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/medical-calculator'
```

## CURB-65 with a pending lab result

[Try the prompt in Harness](../../README.md#quick-start) or [replay the two calls](https://uni-medical.github.io/med-e1/#medical-calculator.navigator). The [CURB-65 formula](formulas/curb65/README.md) can report the range supported by the available data while a lab result is pending.

```json
{
  "formula": "curb65",
  "inputs": {
    "age_years": 72,
    "confusion": 0,
    "respiratory_rate": 32,
    "systolic_bp": 112,
    "diastolic_bp": 68
  }
}
```

- **Before the lab result** · `results.possible_score_range` is `[2, 3]`. The known items score 2 and `results.missing_inputs` identifies `urea_mmol_l`.
- **After the lab result** · Add `"bun_mg_dl": 28` to `inputs`. The calculator converts BUN to 10 mmol/L of urea and returns `"curb65_score": 3`. The response includes the point breakdown and the [original study](https://pubmed.ncbi.nlm.nih.gov/12728155/).

## What the model sees

The tool's description, as a session receives it:

> Compute a published clinical formula or score and return the result, the formula text and its source; when the name is not one of the computed formulas it returns the published criteria (the points and thresholds) for that score instead of an error — MDCalc's when MDCalc holds the score, otherwise the indexed clinical criteria and definitions (NEWS2, Beers, STOPP/START, Sepsis-3, and the rest). Computes: body size and renal function (BMI, BSA, ideal body weight, CKD-EPI 2021 eGFR, Cockcroft-Gault), electrolytes and acid-base (anion gap, corrected sodium, osmolality, osmolal gap, A-a gradient, FENa, FEUrea, Winter's formula), labs (HbA1c-eAG, Friedewald LDL, MAP, corrected calcium, transferrin saturation), liver and haematology (MELD-Na, FIB-4, BUN:creatinine ratio, ANC), fluids (free water deficit), scores (CHA2DS2-VASc, HAS-BLED, CURB-65, qSOFA, Wells DVT, Wells PE, Child-Pugh, GCS, corrected QT, PERC, HEART, AIMS65, Alvarado, AUDIT-C, CAGE, Light's criteria) and study measures (test performance from a 2x2 table, effect size). Formula ids and common short names are accepted. A rule that is a disjunction (Light's criteria) answers from the criteria the inputs allow and asks only for what is still needed to exclude the alternative; its result names the criteria met. An item-based score whose case lacks an item (CURB-65 without urea or respiratory rate, qSOFA with only the respiratory rate) returns the points the case supports, the missing items and the range they could add, with the interpretation; the A-a gradient accepts FiO2 as a fraction or a percentage or the inspired O2 tension (PiO2) directly, takes the respiratory exchange ratio R, and, with no PaCO2 sent, computes at the normal 40 mm Hg and says so. Call with no formula to list the computed ones; call with a formula and no inputs to read its formula text, its inputs and its source without computing anything; a score outside that list (an ACR/EULAR criterion, a decision rule) returns its MDCalc criteria and points, or the indexed published criterion when MDCalc does not hold it.

Parameters:

```json
{
  "type": "object",
  "properties": {
    "formula": {
      "type": "string",
      "description": "formula id or common name (e.g. curb65, CURB-65, egfr, cockcroft-gault); omit to list all"
    },
    "inputs": {
      "description": "object of named inputs, e.g. {\"age_years\":72,\"confusion\":0,\"respiratory_rate\":32,\"systolic_bp\":112,\"diastolic_bp\":68,\"bun_mg_dl\":28}. Pass an object, not a string; the common short names (age, sbp, scr) are mapped, and an input name may carry its unit (bicarbonate_meq_l, platelets_k_ul, age_year) or a value may be text with its unit (\"8 mmol/L\"). Omit unknown inputs or pass null. Missing required inputs are listed in the error. CURB-65 can return a score range with missing items. Supply urea in mmol/L as urea_mmol_l or blood urea nitrogen in mg/dL as bun_mg_dl."
    }
  }
}
```

## Data

The built-in formulas need no Hugging Face blob.
For additional scores, download the optional blob from [`mdcalc`](../mdcalc/README.md#data).
See [data setup](../../README.md#data) for download locations and access.
