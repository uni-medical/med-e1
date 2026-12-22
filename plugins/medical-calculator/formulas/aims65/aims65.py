# The `aims65` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _aims65(i):
    score = 0
    parts = {}
    if _num(i, 'albumin_g_dl') < 3.0:
        score += 1; parts['albumin < 3 g/dL'] = 1
    if _num(i, 'inr') > 1.5:
        score += 1; parts['INR > 1.5'] = 1
    if _yn(i, 'altered_mentation'):
        score += 1; parts['altered mental status'] = 1
    if _num(i, 'systolic_bp') < 90:
        score += 1; parts['systolic BP < 90'] = 1
    if _num(i, 'age_years') > 65:
        score += 1; parts['age > 65'] = 1
    return {'aims65_score': score, 'points': parts}


formula('aims65', 'AIMS65 score (upper GI bleeding mortality)',
        {'albumin_g_dl': 'g/dL', 'inr': 'INR', 'altered_mentation': '0/1',
         'systolic_bp': 'mm Hg', 'age_years': 'years'},
        'One point each: albumin < 3 g/dL, INR > 1.5, altered mental status, SBP < 90 mm Hg, age > 65; '
        'total 0-5',
        'Saltzman JR, Tabak YP, Hyett BH, et al. A simple risk score accurately predicts in-hospital '
        'mortality, length of stay, and cost in acute upper GI bleeding. Gastrointest Endosc. '
        '2011;74:1215-1221. A score >= 2 marks higher risk; the disposition follows the current GI '
        'bleeding guideline.', _aims65)
