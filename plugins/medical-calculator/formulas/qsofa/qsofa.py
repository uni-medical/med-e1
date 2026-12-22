# The `qsofa` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _qsofa(i):
    """qSOFA on the items the caller sent.

    Like CURB-65, qSOFA is three binary items and a case often gives only one or two.  A call
    with the respiratory rate alone used to fail on the first missing item, although the tool
    describes an item-based score as returning the points the items support.  Compute those,
    name what is missing and the range the missing items could add; the threshold of 2 then
    says whether even the lower bound already decides the risk.
    """
    score = 0
    parts = {}
    missing = []

    def have(k):
        return k in i and i[k] not in (None, '')

    if have('respiratory_rate'):
        if _num(i, 'respiratory_rate') >= 22:
            score += 1; parts['respiratory rate >= 22'] = 1
    else:
        missing.append('respiratory_rate')
    if have('altered_mentation'):
        if _yn(i, 'altered_mentation'):
            score += 1; parts['altered mentation'] = 1
    else:
        missing.append('altered_mentation')
    if have('systolic_bp'):
        if _num(i, 'systolic_bp') <= 100:
            score += 1; parts['systolic BP <= 100'] = 1
    else:
        missing.append('systolic_bp')
    out = {'qsofa_score': score, 'points': parts}
    if missing:
        out['score_is_lower_bound'] = True
        out['missing_inputs'] = missing
        out['possible_score_range'] = [score, score + len(missing)]
        out['note'] = ('qSOFA on the items sent; ' + ', '.join(missing) +
                       ' missing, so the complete score is between ' + str(score) + ' and ' +
                       str(score + len(missing)) + '.')
    return out


def _qsofa_interp(r):
    lo = r['qsofa_score']
    hi = (r.get('possible_score_range') or [lo, lo])[1]
    if lo >= 2:
        text = ('qSOFA 2 or more on the items known: high risk of poor outcome. It prompts '
                'assessment for organ dysfunction; it is not by itself a diagnosis of sepsis.')
    elif hi <= 1:
        text = ('qSOFA 0-1: lower risk. A score below 2 does not rule out sepsis when the '
                'clinical picture suggests it.')
    else:
        text = ('The items known score ' + str(lo) + '-' + str(hi) + '; the threshold is 2, so '
                'the missing item(s) decide the risk category — read the whole case.')
    if r.get('missing_inputs'):
        text += ' (Lower bound: the score is incomplete.)'
    return text


formula('qsofa', 'qSOFA (sepsis risk at the bedside)',
        {'respiratory_rate': 'breaths/min', 'altered_mentation': '0/1', 'systolic_bp': 'mm Hg'},
        'One point each: RR >= 22, altered mentation, SBP <= 100; total 0-3',
        'Singer M, Deutschman CS, Seymour CW, et al. The Third International Consensus Definitions for Sepsis and '
        'Septic Shock (Sepsis-3). JAMA. 2016;315:801-810.', _qsofa, _qsofa_interp)
