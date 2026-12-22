# The `bmi` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


# ------------------------------------------------------------------ body size and renal function
def _bmi(i):
    h = _num(i, 'height_cm') / 100
    w = _num(i, 'weight_kg')
    if h <= 0 or w <= 0:
        raise ValueError('height and weight must be positive')
    return {'bmi_kg_m2': round(w / (h * h), 1)}


def _bmi_interp(r):
    b = r['bmi_kg_m2']
    if b < 18.5:
        return 'Underweight (WHO category, BMI < 18.5).'
    if b < 25:
        return 'Normal range (WHO category, BMI 18.5-24.9).'
    if b < 30:
        return 'Overweight (WHO category, BMI 25.0-29.9).'
    return 'Obesity (WHO category, BMI >= 30).'


formula('bmi', 'Body mass index', {'height_cm': 'cm', 'weight_kg': 'kg'},
        'BMI = weight (kg) / height (m)^2',
        'WHO. Body mass index (BMI). WHO European Region, fact sheet.', _bmi, _bmi_interp)
