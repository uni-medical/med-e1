# The `child_pugh` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _child_pugh(i):
    score = 0
    parts = {}
    bili = _num(i, 'bilirubin_mg_dl')
    score += 1 if bili < 2 else 2 if bili <= 3 else 3
    parts['bilirubin'] = 1 if bili < 2 else 2 if bili <= 3 else 3
    alb = _num(i, 'albumin_g_dl')
    score += 1 if alb > 3.5 else 2 if alb >= 2.8 else 3
    parts['albumin'] = 1 if alb > 3.5 else 2 if alb >= 2.8 else 3
    inr = _num(i, 'inr')
    score += 1 if inr < 1.7 else 2 if inr <= 2.3 else 3
    parts['INR'] = 1 if inr < 1.7 else 2 if inr <= 2.3 else 3
    def grade3(raw, labels):
        # 0/1/2, or a word for the grade: none, mild/grade 1-2, moderate-severe/grade 3-4
        if isinstance(raw, bool):
            return int(raw)
        if isinstance(raw, (int, float)):
            return max(0, min(2, int(raw)))
        if isinstance(raw, str):
            s = raw.strip().lower()
            if s in ('', '0', 'none', 'no', 'absent'):
                return 0
            if s in ('1', 'mild', 'grade 1', 'grade 1-2', 'grade 1-2 '):
                return 1
            if s in ('2', 'moderate', 'severe', 'moderate-severe', 'grade 3', 'grade 4', 'grade 3-4'):
                return 2
        return 0
    asc = grade3(i.get('ascites'), None)
    score += asc; parts['ascites'] = asc
    enc = grade3(i.get('encephalopathy'), None)
    score += enc; parts['encephalopathy'] = enc
    grade = 'A' if score <= 6 else 'B' if score <= 9 else 'C'
    return {'child_pugh_score': score, 'child_pugh_grade': grade, 'points': parts}


formula('child_pugh', 'Child-Pugh score',
        {'bilirubin_mg_dl': 'mg/dL', 'albumin_g_dl': 'g/dL', 'inr': 'INR',
         'ascites': '0 none, 1 mild, 2 moderate-severe', 'encephalopathy': '0 none, 1 grade 1-2, 2 grade 3-4'},
        'Bilirubin <2/2-3/>3; albumin >3.5/2.8-3.5/<2.8; INR <1.7/1.7-2.3/>2.3; ascites none/mild/moderate-severe; '
        'encephalopathy none/grade 1-2/grade 3-4; each 1-3 points, total 5-15',
        'Child CG, Turcotte JG. Surgery and portal hypertension. 1964; Pugh RN, Murray-Lyon IM, Dawson JL, et al. '
        'Transection of the oesophagus for bleeding oesophageal varices. Br J Surg. 1973;60:646-649.', _child_pugh)
