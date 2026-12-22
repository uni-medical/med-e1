# The `serum_osmolality` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _osm(i):
    return {'calculated_osmolality_mosm_kg': round(
        2 * _num(i, 'sodium') + _num(i, 'glucose_mg_dl') / 18 + _num(i, 'bun_mg_dl') / 2.8, 1)}


formula('serum_osmolality', 'Calculated serum osmolality',
        {'sodium': 'mmol/L', 'glucose_mg_dl': 'mg/dL', 'bun_mg_dl': 'BUN, mg/dL'},
        'Osm = 2 x Na + glucose/18 + BUN/2.8',
        'Arithmetic definition used by clinical chemistry laboratories; measure osmolality directly when the gap '
        'matters.', _osm)
