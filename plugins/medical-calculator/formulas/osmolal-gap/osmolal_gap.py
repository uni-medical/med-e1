# The `osmolal_gap` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _osm_gap(i):
    calc = 2 * _num(i, 'sodium') + _num(i, 'glucose_mg_dl') / 18 + _num(i, 'bun_mg_dl') / 2.8
    return {'osmolal_gap_mosm_kg': round(_num(i, 'measured_osmolality') - calc, 1)}


formula('osmolal_gap', 'Osmolal gap',
        {'measured_osmolality': 'mOsm/kg', 'sodium': 'mmol/L', 'glucose_mg_dl': 'mg/dL', 'bun_mg_dl': 'mg/dL'},
        'Osmolal gap = measured osmolality - (2 x Na + glucose/18 + BUN/2.8)',
        'Arithmetic definition; an elevated gap suggests unmeasured osmoles.', _osm_gap)
