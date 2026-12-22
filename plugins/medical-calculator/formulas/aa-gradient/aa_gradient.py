# The `aa_gradient` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _aa(i):
    # The question may give the inspired oxygen tension (PiO2) directly instead of FiO2 and
    # barometric pressure, and it may name the respiratory exchange ratio R.  Both are the
    # alveolar gas equation's own terms; accept them rather than rejecting a calculable case
    # (e.g. pio2=130, paco2=48, pa_o2=58, r=0.8, which would otherwise be computed by hand).
    assumed = None
    pio2 = None
    if i.get('pio2_mmhg') not in (None, ''):
        pio2 = _num(i, 'pio2_mmhg')
    r = _opt(i, 'respiratory_exchange_ratio', 0.8)
    if r <= 0:
        raise ValueError('respiratory_exchange_ratio must be positive')
    if i.get('paco2_mmhg') not in (None, ''):
        paco2 = _num(i, 'paco2_mmhg')
    else:
        # A question often gives PaO2 and FiO2 but no PaCO2.  Compute the gradient at the normal
        # PaCO2 of 40 mm Hg and say so, instead of failing the call with an error where a usable
        # estimate is possible.
        paco2 = 40.0
        assumed = 40.0
    if pio2 is not None:
        pao2_alv = pio2 - paco2 / r
        fio2_used = None
        patm_used = None
    else:
        fio2 = _opt(i, 'fio2', 0.21)
        # A model sometimes sends FiO2 as a percentage (21) where the formula takes a fraction.
        if fio2 > 1:
            fio2 = fio2 / 100.0
        patm = _opt(i, 'atmospheric_pressure_mmhg', 760)
        pao2_alv = fio2 * (patm - 47) - paco2 / r
        fio2_used = fio2
        patm_used = patm
    pao2 = _num(i, 'pao2_mmhg')
    out = {'alveolar_po2_mmhg': round(pao2_alv, 1), 'aa_gradient_mmhg': round(pao2_alv - pao2, 1),
           'respiratory_exchange_ratio_used': r}
    if fio2_used is not None:
        out['fio2_used'] = round(fio2_used, 3)
        out['atmospheric_pressure_used_mmhg'] = patm_used
    if pio2 is not None:
        out['pio2_used_mmhg'] = pio2
    if assumed is not None:
        out['assumed_paco2_mmhg'] = assumed
        out['note'] = ('PaCO2 was not sent: the gradient is computed at the normal PaCO2 of 40 mm Hg. '
                       'Send paco2_mmhg for the measured value.')
    return out


formula('aa_gradient', 'Alveolar-arterial oxygen gradient',
        {'pao2_mmhg': 'PaO2, mm Hg', 'paco2_mmhg': 'PaCO2, mm Hg',
         'fio2': 'fraction or percent, default 0.21',
         'pio2_mmhg': 'inspired O2 tension, mm Hg (alternative to fio2 + atmospheric pressure)',
         'respiratory_exchange_ratio': 'R, default 0.8',
         'atmospheric_pressure_mmhg': 'default 760'},
        'PAO2 = FiO2 x (Patm - 47) - PaCO2/R, or PAO2 = PiO2 - PaCO2/R; A-a gradient = PAO2 - PaO2',
        'Alveolar gas equation (standard respiratory physiology; see a physiology text for the derivation).', _aa)
