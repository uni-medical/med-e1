# The `audit_c` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _audit_c(i):
    vals = []
    for key in ('frequency', 'quantity', 'binge'):
        v = _num(i, key)
        if v < 0 or v > 4:
            raise ValueError(f'{key} must be 0-4')
        vals.append(int(v))
    return {'audit_c_score': sum(vals), 'points': dict(zip(('frequency', 'quantity', 'binge'), vals))}


formula('audit_c', 'AUDIT-C (alcohol use)',
        {'frequency': '0-4 (drinking frequency)', 'quantity': '0-4 (typical number of drinks)',
         'binge': '0-4 (frequency of 6 or more drinks)'},
        'Sum of the three AUDIT-C questions, each scored 0-4; total 0-12',
        'Bush K, Kivlahan DR, McDonell MB, et al. The AUDIT alcohol consumption questions (AUDIT-C). '
        'Arch Intern Med. 1998;158:1789-1795. A score >= 4 in men or >= 3 in women is a positive screen; '
        'the threshold and the next step are in the current screening guideline.',
        _audit_c, lambda r: 'A score >= 4 in men or >= 3 in women is a positive screen (original validation).')
