# The `ideal_body_weight` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _ibw(i):
    height_in = _num(i, 'height_cm') / 2.54
    male = _yn(i, 'male')
    base = 50.0 if male else 45.5
    return {'ideal_body_weight_kg': round(base + 2.3 * max(0.0, height_in - 60), 1)}


formula('ideal_body_weight', 'Ideal body weight (Devine)',
        {'height_cm': 'cm', 'male': '1 for male, 0 for female'},
        'Men: 50 kg + 2.3 kg per inch over 5 ft; women: 45.5 kg + 2.3 kg per inch over 5 ft',
        'Devine BJ. Gentamicin therapy. Drug Intell Clin Pharm. 1974;8:650-655.', _ibw)
