# The `corrected_sodium` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _corr_na(i):
    na, glu = _num(i, 'sodium'), _num(i, 'glucose_mg_dl')
    return {'corrected_sodium_mmol_l': round(na + 0.024 * (glu - 100), 1)}


formula('corrected_sodium', 'Sodium corrected for hyperglycemia (Katz)',
        {'sodium': 'measured Na, mmol/L', 'glucose_mg_dl': 'glucose, mg/dL'},
        'Corrected Na = measured Na + 0.024 x (glucose (mg/dL) - 100)',
        'Katz MA. Hyperglycemia-induced hyponatremia: calculation of expected serum sodium depression. '
        'N Engl J Med. 1973;289:843-844.', _corr_na)
