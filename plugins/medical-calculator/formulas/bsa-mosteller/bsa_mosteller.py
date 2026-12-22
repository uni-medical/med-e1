# The `bsa_mosteller` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _bsa_mosteller(i):
    return {'bsa_m2': round(math.sqrt(_num(i, 'height_cm') * _num(i, 'weight_kg') / 3600), 2)}


formula('bsa_mosteller', 'Body surface area (Mosteller)', {'height_cm': 'cm', 'weight_kg': 'kg'},
        'BSA (m^2) = sqrt(height (cm) x weight (kg) / 3600)',
        'Mosteller RD. Simplified calculation of body-surface area. N Engl J Med. 1987;317:1098.',
        _bsa_mosteller)
