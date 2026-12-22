# The `bun_creatinine_ratio` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _bun_cr(i):
    cr = _num(i, 'creatinine_mg_dl')
    if cr <= 0:
        raise ValueError('creatinine must be positive')
    return {'bun_creatinine_ratio': round(_num(i, 'bun_mg_dl') / cr, 1)}


formula('bun_creatinine_ratio', 'BUN to creatinine ratio',
        {'bun_mg_dl': 'BUN, mg/dL', 'creatinine_mg_dl': 'serum creatinine, mg/dL'},
        'BUN:creatinine ratio = BUN (mg/dL) / creatinine (mg/dL)',
        'Arithmetic definition; a ratio above about 20:1 suggests a prerenal cause, but the value depends on '
        'the clinical setting (see a nephrology reference).', _bun_cr)
