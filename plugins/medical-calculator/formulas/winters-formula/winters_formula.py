# The `winters_formula` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _winters(i):
    hco3 = _num(i, 'bicarbonate')
    return {'expected_paco2_mmhg': round(1.5 * hco3 + 8, 1),
            'expected_range_mmhg': f'{round(1.5 * hco3 + 6, 1)}-{round(1.5 * hco3 + 10, 1)}'}


formula('winters_formula', "Winter's formula (expected PaCO2 in metabolic acidosis)",
        {'bicarbonate': 'HCO3, mmol/L'},
        'Expected PaCO2 = 1.5 x HCO3 + 8 (range +/- 2)',
        'Winters RW, Engel K, Dell RB. Acid-Base Physiology in Medicine. 1967; the formula as stated in standard '
        'acid-base reviews.', _winters)
