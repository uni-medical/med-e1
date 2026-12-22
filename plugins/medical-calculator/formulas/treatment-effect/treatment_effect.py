# The `treatment_effect` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _effect(i):
    a, b = _num(i, 'events_exposed'), _num(i, 'total_exposed')
    c, d = _num(i, 'events_unexposed'), _num(i, 'total_unexposed')
    if a > b or c > d or b <= 0 or d <= 0:
        raise ValueError('events cannot exceed totals; totals must be positive')
    r1, r0 = a / b, c / d
    arr = r0 - r1
    rr = r1 / r0 if r0 > 0 else None
    rrr = 1 - rr if rr is not None else None
    # odds ratio with Haldane correction when a cell is empty
    aa, bb, cc, dd = a or 0.5, (b - a) or 0.5, c or 0.5, (d - c) or 0.5
    odds = (aa * dd) / (bb * cc)
    nnt = (1 / abs(arr)) if arr != 0 else None
    return {'risk_exposed': round(r1, 4), 'risk_unexposed': round(r0, 4),
            'absolute_risk_reduction': round(arr, 4),
            'relative_risk': round(rr, 3) if rr is not None else None,
            'relative_risk_reduction': round(rrr, 3) if rrr is not None else None,
            'odds_ratio': round(odds, 3),
            'number_needed_to_treat_or_harm': round(nnt, 1) if nnt is not None else None,
            'direction': 'benefit' if arr > 0 else ('harm' if arr < 0 else 'none')}


formula('treatment_effect', 'Effect size from a two-group outcome table',
        {'events_exposed': 'events in treated/exposed group', 'total_exposed': 'group size',
         'events_unexposed': 'events in control/unexposed group', 'total_unexposed': 'group size'},
        'Risk = events/total; RR = risk_exposed/risk_unexposed; ARR = risk_unexposed - risk_exposed; '
        'RRR = 1 - RR; NNT = 1/|ARR|; OR = (a x d)/(b x c) with the observed cell counts',
        'Arithmetic definitions of effect measures (see a clinical epidemiology text, e.g. Fletcher, Fletcher & '
        'Fletcher, Clinical Epidemiology, for the measures and their interpretation).', _effect)
