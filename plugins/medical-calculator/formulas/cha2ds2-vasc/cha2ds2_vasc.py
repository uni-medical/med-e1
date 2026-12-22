# The `cha2ds2_vasc` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


# ------------------------------------------------------------------ clinical scores
def _cha(i):
    score = 0
    parts = {}
    for key, label, pts in [
        ('congestive_heart_failure', 'congestive heart failure', 1),
        ('hypertension', 'hypertension', 1),
        ('age_75_or_older', 'age >= 75', 2),
        ('diabetes', 'diabetes', 1),
        ('stroke_tia_thromboembolism', 'stroke/TIA/thromboembolism', 2),
        ('vascular_disease', 'vascular disease', 1),
        ('age_65_to_74', 'age 65-74', 1),
        ('female', 'female sex', 1),
    ]:
        if _yn(i, key):
            score += pts
            parts[label] = pts
    return {'cha2ds2_vasc_score': score, 'points': parts}


formula('cha2ds2_vasc', 'CHA2DS2-VASc score',
        {'congestive_heart_failure': '0/1', 'hypertension': '0/1', 'age_75_or_older': '0/1',
         'diabetes': '0/1', 'stroke_tia_thromboembolism': '0/1', 'vascular_disease': '0/1',
         'age_65_to_74': '0/1', 'female': '0/1'},
        'C 1, H 1, A2 (>=75) 2, D 1, S2 2, V 1, A (65-74) 1, Sc 1; total 0-9',
        'Lip GYH, Nieuwlaat R, Pisters R, et al. Refining clinical risk stratification for predicting stroke and '
        'thromboembolism in atrial fibrillation. Chest. 2010;137:263-272. Use the current ACC/AHA atrial '
        'fibrillation guideline for the treatment threshold.', _cha)
