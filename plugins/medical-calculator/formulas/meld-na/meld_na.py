# The `meld_na` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


# ------------------------------------------------------------------ liver, haematology, fluids
def _meld_na(i):
    bili = max(1.0, _num(i, 'bilirubin_mg_dl'))
    inr = max(1.0, _num(i, 'inr'))
    creat = 4.0 if _yn(i, 'dialysis') else min(4.0, max(1.0, _num(i, 'creatinine_mg_dl')))
    na = min(137.0, max(125.0, _num(i, 'sodium')))
    meld = 3.78 * math.log(bili) + 11.2 * math.log(inr) + 9.57 * math.log(creat) + 6.43
    meld = round(meld, 1)
    meld_na = round(meld + 1.32 * (137 - na) - 0.033 * meld * (137 - na), 1)
    return {'meld': meld, 'meld_na': meld_na}


formula('meld_na', 'MELD-Na (liver transplant waitlist mortality)',
        {'bilirubin_mg_dl': 'total bilirubin, mg/dL (floor 1.0)',
         'inr': 'INR (floor 1.0)', 'creatinine_mg_dl': 'mg/dL (floor 1.0, cap 4.0)',
         'sodium': 'mmol/L (bounded 125-137)', 'dialysis': '1 if dialysis at least twice in the past week'},
        'MELD = 3.78 x ln(bilirubin) + 11.2 x ln(INR) + 9.57 x ln(creatinine) + 6.43; '
        'MELD-Na = MELD + 1.32 x (137 - Na) - 0.033 x MELD x (137 - Na)',
        'Kim WR, Biggins SW, Kremers WK, et al. Hyponatremia and mortality among patients on the liver-transplant '
        'waiting list. N Engl J Med. 2008;359:1018-1026; UNOS/OPTN MELD-Na allocation policy.', _meld_na)
