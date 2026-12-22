# The `perc` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _perc(i):
    keys = ('age_50_or_older', 'heart_rate_100_or_more', 'oxygen_saturation_below_95',
            'hemoptysis', 'estrogen_use', 'prior_dvt_pe', 'unilateral_leg_swelling',
            'surgery_trauma_4wk')
    if sum(1 for k in keys if k in i) < 5:
        # A rule-out that defaults seven unstated criteria to "absent" answers 0 points for a
        # patient whose history was never sent.  Ask for the full set instead of a false negative.
        raise ValueError('PERC is a rule-out: send all eight criteria explicitly, 0 for absent '
                         '(age_50_or_older, heart_rate_100_or_more, oxygen_saturation_below_95, '
                         'hemoptysis, estrogen_use, prior_dvt_pe, unilateral_leg_swelling, '
                         'surgery_trauma_4wk)')
    score = 0
    parts = {}
    for key, label in [('age_50_or_older', 'age >= 50'), ('heart_rate_100_or_more', 'heart rate >= 100'),
                       ('oxygen_saturation_below_95', 'oxygen saturation < 95%'),
                       ('hemoptysis', 'hemoptysis'), ('estrogen_use', 'estrogen use'),
                       ('prior_dvt_pe', 'prior DVT or PE'),
                       ('unilateral_leg_swelling', 'unilateral leg swelling'),
                       ('surgery_trauma_4wk', 'surgery or trauma within 4 weeks')]:
        if _yn(i, key):
            score += 1
            parts[label] = 1
    return {'perc_points': score, 'positive_criteria': parts}


formula('perc', 'PERC rule (pulmonary embolism rule-out criteria)',
        {'age_50_or_older': '0/1', 'heart_rate_100_or_more': '0/1',
         'oxygen_saturation_below_95': '0/1', 'hemoptysis': '0/1', 'estrogen_use': '0/1',
         'prior_dvt_pe': '0/1', 'unilateral_leg_swelling': '0/1', 'surgery_trauma_4wk': '0/1'},
        'One point per criterion: age >= 50, HR >= 100, SpO2 < 95%, hemoptysis, estrogen use, prior '
        'DVT/PE, unilateral leg swelling, surgery/trauma within 4 weeks. 0 points = PERC negative',
        'Kline JA, Mitchell AM, Kabrhel C, et al. Clinical criteria to prevent unnecessary diagnostic '
        'testing in emergency department patients with suspected pulmonary embolism. J Thromb Haemost. '
        '2004;2:1244-1250. PERC applies only when the clinician has already judged the pre-test '
        'probability low; it is not a screening test for every patient.', _perc,
        lambda r: ('PERC negative (0 points): in a patient already judged to have low pre-test '
                   'probability, PE can be excluded without D-dimer or imaging. Any point makes PERC '
                   'positive and it cannot be used to rule out PE.' if r['perc_points'] == 0 else
                   'PERC positive: the rule does not exclude PE; continue with the pathway for the '
                   'pre-test probability (D-dimer or imaging) in the current guideline.'))
