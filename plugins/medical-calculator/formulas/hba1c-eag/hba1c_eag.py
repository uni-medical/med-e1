# The `hba1c_eag` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


# ------------------------------------------------------------------ labs
def _eag(i):
    a1c = _num(i, 'hba1c_percent')
    return {'estimated_average_glucose_mg_dl': round(28.7 * a1c - 46.7, 0)}


formula('hba1c_eag', 'Estimated average glucose from HbA1c (ADAG)',
        {'hba1c_percent': 'HbA1c, %'},
        'eAG (mg/dL) = 28.7 x HbA1c - 46.7',
        'Nathan DM, Kuenen J, Borg R, et al. Translating the A1C assay into estimated average glucose values. '
        'Diabetes Care. 2008;31:1473-1478.', _eag)
