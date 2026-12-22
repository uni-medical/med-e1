# The `fena` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _fena(i):
    una, pna = _num(i, 'urine_sodium'), _num(i, 'plasma_sodium')
    ucr, pcr = _num(i, 'urine_creatinine'), _num(i, 'plasma_creatinine')
    if pna == 0 or ucr == 0:
        raise ValueError('plasma sodium and urine creatinine must be non-zero')
    return {'fena_percent': round(una * pcr / (pna * ucr) * 100, 2)}


formula('fena', 'Fractional excretion of sodium (FENa)',
        {'urine_sodium': 'mmol/L', 'plasma_sodium': 'mmol/L', 'urine_creatinine': 'mg/dL',
         'plasma_creatinine': 'mg/dL'},
        'FENa = (UNa x PCr) / (PNa x UCr) x 100',
        'Arithmetic definition used in nephrology; see KDIGO AKI guideline for the clinical use and its limits.',
        _fena)
