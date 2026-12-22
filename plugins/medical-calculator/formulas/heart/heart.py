# The `heart` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _heart(i):
    score = 0
    parts = {}
    for key, label, lo, hi in [('history_score', 'history', 0, 2), ('ecg_score', 'ECG', 0, 2)]:
        v = _num(i, key)
        if v < lo or v > hi:
            raise ValueError(f'{key} must be 0, 1 or 2')
        score += int(v); parts[label] = int(v)
    age = _num(i, 'age_years')
    ap = 2 if age >= 65 else (1 if age >= 45 else 0)
    if ap:
        score += ap; parts['age ' + ('>= 65' if ap == 2 else '45-64')] = ap
    rf = _opt(i, 'risk_factors', 0)
    rp = 2 if rf >= 3 else (1 if rf >= 1 else 0)
    if rp:
        score += rp; parts['risk factors'] = rp
    tp = _num(i, 'troponin_score')
    if tp < 0 or tp > 2:
        raise ValueError('troponin_score must be 0, 1 or 2')
    score += int(tp); parts['troponin'] = int(tp)
    return {'heart_score': score, 'points': parts}


formula('heart', 'HEART score (chest pain)',
        {'history_score': '0-2', 'ecg_score': '0-2', 'age_years': 'years',
         'risk_factors': 'number of risk factors (0-1 = 0 points, 1-2 = 1, >= 3 = 2)',
         'troponin_score': '0-2'},
        'History 0-2, ECG 0-2, Age (<45 = 0, 45-64 = 1, >= 65 = 2), Risk factors (>= 3 = 2, 1-2 = 1, '
        '0 = 0), Troponin 0-2; total 0-10',
        'Six AJ, Backus BE, Kelder JC. Chest pain in the emergency room: value of the HEART score. '
        'Neth Heart J. 2008;16:191-196. The score stratifies; the disposition follows the current '
        'chest-pain guideline for the score band.', _heart,
        lambda r: ('0-3 low risk; 4-6 moderate risk; 7-10 high risk (the bands of the original '
                   'validation).'))
