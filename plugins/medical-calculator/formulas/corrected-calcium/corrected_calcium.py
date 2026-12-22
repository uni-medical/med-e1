# The `corrected_calcium` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _corrected_calcium(i):
    return {'corrected_calcium_mg_dl': round(_num(i, 'calcium_mg_dl') + 0.8 * (4.0 - _num(i, 'albumin_g_dl')), 2)}


formula('corrected_calcium', 'Calcium corrected for albumin',
        {'calcium_mg_dl': 'measured total calcium, mg/dL', 'albumin_g_dl': 'serum albumin, g/dL'},
        'Corrected Ca (mg/dL) = measured Ca + 0.8 x (4.0 - albumin (g/dL))',
        'Payne RB, Little AJ, Williams RB, Milner JR. Interpretation of serum calcium in patients with abnormal '
        'serum proteins. Br Med J. 1973;4:643-646.', _corrected_calcium)
