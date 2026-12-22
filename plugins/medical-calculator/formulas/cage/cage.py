# The `cage` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _cage(i):
    yes = [k for k in ('cut_down', 'annoyed', 'guilty', 'eye_opener') if _yn(i, k)]
    return {'cage_score': len(yes), 'positive_items': yes}


formula('cage', 'CAGE questionnaire (alcohol use)',
        {'cut_down': '0/1', 'annoyed': '0/1', 'guilty': '0/1', 'eye_opener': '0/1'},
        'One point per yes: Cut down, Annoyed, Guilty, Eye-opener; total 0-4',
        'Ewing JA. Detecting alcoholism: the CAGE questionnaire. JAMA. 1984;252:1905-1907. A score of '
        '2 or more is a positive screen; it does not measure consumption or severity.', _cage,
        lambda r: 'A score of 2 or more is a positive screen for problem drinking.')
