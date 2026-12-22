# The `wells_dvt` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _wells_dvt(i):
    score = 0
    parts = {}
    for key, label, pts in [
        ('active_cancer', 'active cancer', 1), ('paralysis_paresis_recent_immobilization', 'paralysis/paresis/recent immobilization', 1),
        ('bedridden_recent_surgery', 'bedridden > 3 days or major surgery < 12 weeks', 1),
        ('deep_vein_tenderness', 'deep venous tenderness', 1), ('entire_leg_swollen', 'entire leg swollen', 1),
        ('calf_swelling', 'calf swelling > 3 cm', 1), ('pitting_edema', 'pitting edema', 1),
        ('collateral_superficial_veins', 'collateral superficial veins', 1),
        ('previous_dvt', 'previous DVT', 1), ('alternative_diagnosis', 'alternative diagnosis at least as likely', -2),
    ]:
        if _yn(i, key):
            score += pts
            parts[label] = pts
    return {'wells_dvt_score': score, 'points': parts}


formula('wells_dvt', 'Wells score for deep vein thrombosis',
        {'active_cancer': '0/1', 'paralysis_paresis_recent_immobilization': '0/1',
         'bedridden_recent_surgery': '0/1', 'deep_vein_tenderness': '0/1', 'entire_leg_swollen': '0/1',
         'calf_swelling': '0/1', 'pitting_edema': '0/1', 'collateral_superficial_veins': '0/1',
         'previous_dvt': '0/1', 'alternative_diagnosis': '0/1 (-2 points)'},
        'One point per clinical item; alternative diagnosis at least as likely = -2; total -2 to 9',
        'Wells PS, Anderson DR, Bormanis J, et al. Value of assessment of pretest probability of deep-vein '
        'thrombosis in clinical management. Lancet. 1997;350:1795-1798.', _wells_dvt)
