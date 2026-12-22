# The `cockcroft_gault` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _cg(i):
    age, wt = _num(i, 'age_years'), _num(i, 'weight_kg')
    scr = _scr_mg_dl(i)
    female = _yn(i, 'female')
    if scr <= 0:
        raise ValueError('creatinine must be positive')
    crcl = (140 - age) * wt / (72 * scr) * (0.85 if female else 1.0)
    return {'creatinine_clearance_ml_min': round(crcl, 1)}


formula('cockcroft_gault', 'Creatinine clearance (Cockcroft-Gault)',
        {'age_years': 'years', 'weight_kg': 'kg', 'creatinine_mg_dl': 'serum creatinine, mg/dL',
         'female': '1 for female, 0 for male'},
        'CrCl = (140 - age) x weight (kg) / (72 x Scr) x 0.85 (if female)',
        'Cockcroft DW, Gault MH. Prediction of creatinine clearance from serum creatinine. '
        'Nephron. 1976;16:31-41.', _cg)
