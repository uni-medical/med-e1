# The `ldl_friedewald` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _ldl(i):
    tc, hdl, tg = _num(i, 'total_cholesterol'), _num(i, 'hdl'), _num(i, 'triglycerides')
    if tg <= 0:
        raise ValueError('triglycerides must be positive')
    return {'ldl_mg_dl': round(tc - hdl - tg / 5, 0)}


formula('ldl_friedewald', 'LDL cholesterol (Friedewald)',
        {'total_cholesterol': 'mg/dL', 'hdl': 'mg/dL', 'triglycerides': 'mg/dL'},
        'LDL = total cholesterol - HDL - triglycerides/5 (mg/dL)',
        'Friedewald WT, Levy RI, Fredrickson DS. Estimation of the concentration of low-density lipoprotein '
        'cholesterol in plasma. Clin Chem. 1972;18:499-502.', _ldl)
