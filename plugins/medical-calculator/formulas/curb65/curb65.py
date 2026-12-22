# The `curb65` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _curb(i):
    """CURB-65 on the items the caller sent.

    A case vignette often gives the confusion, blood pressure and age but no urea or respiratory
    rate (or names BUN in mg/dL).  A score that fails on the first missing item gives a session
    with three of five items and a decisive score of 3 no result at all, leaving it to score the
    case by hand.  Compute the points the inputs support, name the items that are still missing,
    and state the range they could add; the interpretation then says whether even the lower
    bound already decides the disposition.
    """
    score = 0
    parts = {}
    missing = []

    def have(k):
        return k in i and i[k] not in (None, '')

    if have('confusion'):
        if _yn(i, 'confusion'):
            score += 1
            parts['confusion'] = 1
    else:
        missing.append('confusion')
    # CURB-65 scores urea in mmol/L; a US case gives BUN in mg/dL.  Convert it
    # (BUN mg/dL / 2.8 = urea mmol/L) instead of failing the call on the unit.
    if have('urea_mmol_l'):
        urea = _num(i, 'urea_mmol_l')
    elif have('bun_mg_dl'):
        urea = _num(i, 'bun_mg_dl') / 2.8
        parts['urea_mmol_l (from BUN mg/dL)'] = round(urea, 1)
    else:
        urea = None
        missing.append('urea_mmol_l')
    if urea is not None and urea > 7:
        score += 1
        parts['urea > 7 mmol/L'] = 1
    if have('respiratory_rate'):
        if _num(i, 'respiratory_rate') >= 30:
            score += 1
            parts['respiratory rate >= 30'] = 1
    else:
        missing.append('respiratory_rate')
    # The pressure item is one point for SBP < 90 OR DBP <= 60.  A single value below its
    # threshold already scores; a single normal value cannot exclude the other half of the item.
    bp = None
    if have('systolic_bp') or have('diastolic_bp'):
        bp = 0
        if have('systolic_bp') and _num(i, 'systolic_bp') < 90:
            bp = 1
        if have('diastolic_bp') and _num(i, 'diastolic_bp') <= 60:
            bp = 1
        if bp == 0 and not (have('systolic_bp') and have('diastolic_bp')):
            bp = None
    if bp is None:
        missing.append('systolic_bp/diastolic_bp')
    elif bp:
        score += 1
        parts['blood pressure low'] = 1
    if have('age_years'):
        if _num(i, 'age_years') >= 65:
            score += 1
            parts['age >= 65'] = 1
    else:
        missing.append('age_years')
    out = {'curb65_score': score, 'points': parts}
    if missing:
        out['score_is_lower_bound'] = True
        out['missing_inputs'] = missing
        out['possible_score_range'] = [score, score + len(missing)]
        out['note'] = ('CURB-65 on the items sent; ' + ', '.join(missing) +
                       ' missing, so the complete score is between ' + str(score) + ' and ' +
                       str(score + len(missing)) + '.')
    return out


def _curb_interp(r):
    lo = r['curb65_score']
    hi = (r.get('possible_score_range') or [lo, lo])[1]
    if lo >= 3:
        text = ('Severe pneumonia by CURB-65 (3 or more points on the items known; 4-5: consider '
                'intensive care). The score supports admission, not outpatient treatment.')
    elif hi <= 1:
        text = 'Low risk (0-1 points): outpatient treatment may be appropriate.'
    elif hi == 2:
        text = 'Moderate risk (2 points): consider a short stay or admission.'
    else:
        text = ('The items known score ' + str(lo) + '-' + str(hi) + '; the disposition depends on '
                'the missing items, so read the whole case.')
    if r.get('missing_inputs'):
        text += ' (Lower bound: the score is incomplete.)'
    return text


formula('curb65', 'CURB-65 (pneumonia severity)',
        {'confusion': '0/1', 'urea_mmol_l': 'mmol/L', 'respiratory_rate': 'breaths/min',
         'systolic_bp': 'mm Hg', 'diastolic_bp': 'mm Hg', 'age_years': 'years'},
        'One point each: confusion, urea > 7 mmol/L, RR >= 30, SBP < 90 or DBP <= 60, age >= 65; total 0-5',
        'Lim WS, van der Eerden MM, Laing R, et al. Defining community acquired pneumonia severity on presentation '
        'to hospital. Thorax. 2003;58:377-382.', _curb, _curb_interp)
