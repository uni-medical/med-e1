# The `egfr_ckd_epi_2021` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _ckd_epi(i):
    scr = _scr_mg_dl(i)
    age = _num(i, 'age_years')
    female = _yn(i, 'female')
    if scr <= 0 or age <= 0:
        raise ValueError('creatinine and age must be positive')
    k = 0.7 if female else 0.9
    a = -0.241 if female else -0.302
    egfr = 142 * min(scr / k, 1) ** a * max(scr / k, 1) ** -1.200 * 0.9938 ** age
    if female:
        egfr *= 1.012
    return {'egfr_ml_min_1_73m2': round(egfr, 1)}


formula('egfr_ckd_epi_2021', 'eGFR (CKD-EPI 2021, creatinine, race-free)',
        {'creatinine_mg_dl': 'serum creatinine, mg/dL',
         'creatinine_umol_l': 'serum creatinine, micromol/L (alternative to mg/dL)',
         'age_years': 'years', 'female': '1 for female, 0 for male'},
        'eGFR = 142 x min(Scr/k,1)^a x max(Scr/k,1)^-1.200 x 0.9938^age x 1.012 (if female); '
        'k = 0.7 (female) or 0.9 (male); a = -0.241 (female) or -0.302 (male)',
        'Inker LA, Eneanya ND, Coresh J, et al. New creatinine- and cystatin C-based equations to estimate GFR '
        'without race. N Engl J Med. 2021;385:1737-1749.', _ckd_epi)
