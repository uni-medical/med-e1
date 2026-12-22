# The `transferrin_saturation` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _transferrin_sat(i):
    tibc = _num(i, 'tibc_ug_dl')
    if tibc <= 0:
        raise ValueError('TIBC must be positive')
    return {'transferrin_saturation_percent': round(_num(i, 'iron_ug_dl') / tibc * 100, 1)}


formula('transferrin_saturation', 'Transferrin saturation',
        {'iron_ug_dl': 'serum iron, ug/dL', 'tibc_ug_dl': 'TIBC, ug/dL'},
        'Transferrin saturation (%) = serum iron / TIBC x 100',
        'Arithmetic definition used in the evaluation of iron status (see a hematology reference for the '
        'interpretation with ferritin).', _transferrin_sat)
