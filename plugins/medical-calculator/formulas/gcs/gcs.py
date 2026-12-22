# The `gcs` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _gcs(i):
    eye = int(_num(i, 'eye'))
    verbal = int(_num(i, 'verbal'))
    motor = int(_num(i, 'motor'))
    if not (1 <= eye <= 4 and 1 <= verbal <= 5 and 1 <= motor <= 6):
        raise ValueError('eye 1-4, verbal 1-5, motor 1-6')
    total = eye + verbal + motor
    sev = 'severe (<=8)' if total <= 8 else 'moderate (9-12)' if total <= 12 else 'mild (13-15)'
    return {'gcs_total': total, 'components': {'eye': eye, 'verbal': verbal, 'motor': motor}, 'severity': sev}


formula('gcs', 'Glasgow Coma Scale',
        {'eye': '1-4', 'verbal': '1-5', 'motor': '1-6'},
        'GCS = eye (1-4) + verbal (1-5) + motor (1-6); total 3-15',
        'Teasdale G, Jennett B. Assessment of coma and impaired consciousness. Lancet. 1974;2:81-84.', _gcs)
