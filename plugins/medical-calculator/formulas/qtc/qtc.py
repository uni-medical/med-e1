# The `qtc` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


# ------------------------------------------------------------------ named criteria and scores
def _qtc(i):
    qt = _num(i, 'qt_ms')
    hr = _num(i, 'heart_rate') if 'heart_rate' in i else 60000.0 / _num(i, 'rr_ms')
    if qt <= 0 or hr <= 0:
        raise ValueError('QT and heart rate must be positive')
    rr = 60.0 / hr
    return {'qtc_bazett_ms': round(qt / math.sqrt(rr), 0),
            'qtc_fridericia_ms': round(qt / rr ** (1 / 3), 0),
            'qtc_framingham_ms': round(qt + 154 * (1 - rr), 0),
            'qtc_hodges_ms': round(qt + 1.75 * (hr - 60), 0)}


formula('qtc', 'Corrected QT interval (Bazett, Fridericia, Framingham, Hodges)',
        {'qt_ms': 'QT, ms', 'heart_rate': 'beats/min (or rr_ms)'},
        'QTc Bazett = QT / sqrt(RR); Fridericia = QT / RR^(1/3); Framingham = QT + 154 x (1 - RR); '
        'Hodges = QT + 1.75 x (HR - 60); RR = 60 / HR, in seconds',
        'Bazett HC. An analysis of the time-relations of electrocardiograms. Heart. 1920;7:353-370; '
        'Fridericia LS. Acta Med Scand. 1920;53:469-486. Compare the result with the upper limit of '
        'normal for age and sex in the current cardiology guideline; Bazett overcorrects at high rates.',
        _qtc, lambda r: ('A QTc above about 450 ms in men or 470 ms in women is prolonged; a value '
                         'above 500 ms carries a high risk of torsades. Read the current guideline '
                         'for the threshold that applies to this patient.'))
