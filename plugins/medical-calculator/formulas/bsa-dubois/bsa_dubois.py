# The `bsa_dubois` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _bsa_dubois(i):
    h, w = _num(i, 'height_cm'), _num(i, 'weight_kg')
    return {'bsa_m2': round(0.007184 * h ** 0.725 * w ** 0.425, 2)}


formula('bsa_dubois', 'Body surface area (Du Bois)', {'height_cm': 'cm', 'weight_kg': 'kg'},
        'BSA (m^2) = 0.007184 x height (cm)^0.725 x weight (kg)^0.425',
        'Du Bois D, Du Bois EF. A formula to estimate the approximate surface area if height and weight be known. '
        'Arch Intern Med. 1916;17:863-871.', _bsa_dubois)
