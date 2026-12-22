# The `feurea` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _feurea(i):
    uu, pu = _num(i, 'urine_urea'), _num(i, 'plasma_urea')
    ucr, pcr = _num(i, 'urine_creatinine'), _num(i, 'plasma_creatinine')
    if pu == 0 or ucr == 0:
        raise ValueError('plasma urea and urine creatinine must be non-zero')
    return {'feurea_percent': round(uu * pcr / (pu * ucr) * 100, 2)}


formula('feurea', 'Fractional excretion of urea',
        {'urine_urea': 'mg/dL', 'plasma_urea': 'mg/dL', 'urine_creatinine': 'mg/dL', 'plasma_creatinine': 'mg/dL'},
        'FEUrea = (Uurea x PCr) / (Purea x UCr) x 100',
        'Arithmetic definition; used when diuretics make FENa hard to interpret.', _feurea)
