# The `has_bled` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _hasbled(i):
    score = 0
    parts = {}
    for key, label in [('hypertension', 'uncontrolled hypertension'),
                       ('abnormal_renal_function', 'abnormal renal function'),
                       ('abnormal_liver_function', 'abnormal liver function'),
                       ('stroke', 'prior stroke'), ('bleeding', 'bleeding history or predisposition'),
                       ('labile_inr', 'labile INR'), ('elderly_over_65', 'age > 65'),
                       ('drugs', 'antiplatelet/NSAID use'), ('alcohol', 'alcohol excess')]:
        if _yn(i, key):
            score += 1
            parts[label] = 1
    return {'has_bled_score': score, 'points': parts}


formula('has_bled', 'HAS-BLED score',
        {'hypertension': '0/1', 'abnormal_renal_function': '0/1', 'abnormal_liver_function': '0/1',
         'stroke': '0/1', 'bleeding': '0/1', 'labile_inr': '0/1', 'elderly_over_65': '0/1',
         'drugs': '0/1', 'alcohol': '0/1'},
        'One point each: hypertension, abnormal renal, abnormal liver, stroke, bleeding, labile INR, age > 65, '
        'drugs, alcohol; total 0-9',
        'Pisters R, Lane DA, Nieuwlaat R, et al. A novel user-friendly score (HAS-BLED) to assess 1-year risk of '
        'major bleeding in atrial fibrillation. Chest. 2010;138:1093-1100.', _hasbled)
