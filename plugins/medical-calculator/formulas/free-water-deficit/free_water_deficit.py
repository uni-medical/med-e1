# The `free_water_deficit` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _free_water_deficit(i):
    factor = 0.5 if _yn(i, 'female') else 0.6
    na = _num(i, 'sodium')
    return {'free_water_deficit_l': round(factor * _num(i, 'weight_kg') * (na / 140 - 1), 1)}


formula('free_water_deficit', 'Free water deficit (hypernatremia)',
        {'weight_kg': 'kg', 'sodium': 'serum Na, mmol/L', 'female': '1 for female (0.5), 0 for male (0.6)'},
        'Deficit (L) = 0.6 (men) or 0.5 (women) x weight (kg) x (Na/140 - 1)',
        'Adrogue HJ, Madias NE. Hypernatremia. N Engl J Med. 2000;342:1493-1499; the same authors\' review of '
        'hyponatremia (N Engl J Med. 2000;342:1581-1589) gives the total-body-water estimate.', _free_water_deficit)
