# The `wells_pe` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _wells_pe(i):
    score = 0
    parts = {}
    for key, label, pts in [
        ('clinical_signs_dvt', 'clinical signs of DVT', 3), ('pe_most_likely', 'PE most likely diagnosis', 3),
        ('heart_rate_over_100', 'heart rate > 100', 1.5), ('immobilization_surgery', 'immobilization/surgery in prior 4 weeks', 1.5),
        ('previous_dvt_pe', 'previous DVT/PE', 1.5), ('hemoptysis', 'hemoptysis', 1),
        ('malignancy', 'malignancy', 1),
    ]:
        if _yn(i, key):
            score += pts
            parts[label] = pts
    return {'wells_pe_score': score, 'points': parts}


formula('wells_pe', 'Wells score for pulmonary embolism',
        {'clinical_signs_dvt': '0/1', 'pe_most_likely': '0/1', 'heart_rate_over_100': '0/1',
         'immobilization_surgery': '0/1', 'previous_dvt_pe': '0/1', 'hemoptysis': '0/1', 'malignancy': '0/1'},
        'Clinical signs of DVT 3; PE most likely 3; HR > 100 1.5; immobilization/surgery 1.5; previous DVT/PE 1.5; '
        'hemoptysis 1; malignancy 1',
        'Wells PS, Anderson DR, Rodger M, et al. Excluding pulmonary embolism at the bedside without diagnostic '
        'imaging. Ann Intern Med. 2001;135:98-107.', _wells_pe)
