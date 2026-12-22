# The `alvarado` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _alvarado(i):
    score = 0
    parts = {}
    for key, label, pts in [('migratory_right_lower_quadrant_pain', 'migratory RLQ pain', 1),
                            ('anorexia', 'anorexia', 1), ('nausea_vomiting', 'nausea/vomiting', 1),
                            ('right_lower_quadrant_tenderness', 'RLQ tenderness', 2),
                            ('rebound_tenderness', 'rebound tenderness', 1),
                            ('elevated_temperature', 'elevated temperature', 1),
                            ('leukocytosis', 'leukocytosis', 1), ('left_shift', 'left shift', 1)]:
        if _yn(i, key):
            score += pts; parts[label] = pts
    return {'alvarado_score': score, 'points': parts}


formula('alvarado', 'Alvarado score (appendicitis)',
        {'migratory_right_lower_quadrant_pain': '0/1', 'anorexia': '0/1', 'nausea_vomiting': '0/1',
         'right_lower_quadrant_tenderness': '0/1 (2 points)', 'rebound_tenderness': '0/1',
         'elevated_temperature': '0/1', 'leukocytosis': '0/1', 'left_shift': '0/1'},
        'Migration 1, anorexia 1, nausea/vomiting 1, RLQ tenderness 2, rebound 1, fever 1, '
        'leukocytosis 1, left shift 1; total 0-10',
        'Alvarado A. A practical score for the early diagnosis of acute appendicitis. Ann Emerg Med. '
        '1986;15:557-564. The score supports, and does not replace, the clinical assessment and imaging '
        'pathway in the current guideline.', _alvarado)
