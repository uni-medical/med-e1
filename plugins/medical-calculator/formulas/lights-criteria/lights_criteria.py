# The `lights_criteria` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _lights(i):
    # Light's criteria are a disjunction: one met criterion makes the effusion an exudate, and a
    # session that had already sent the protein ratio above 0.5 did not need serum LDH to be
    # classified.  The formula used to insist on every declared input, so a question that
    # supplied only the ratios it had ended with an error and no result.  Compute every criterion
    # the inputs allow; classify as an exudate as soon as one is met, and ask for the missing
    # inputs only when none is met (a transudate cannot be established without them).
    def have(k):
        return k in i and i[k] not in (None, '')
    out, met = {}, []
    if have('pleural_protein_g_dl') and have('serum_protein_g_dl'):
        pp = _num(i, 'pleural_protein_g_dl') / _num(i, 'serum_protein_g_dl')
        out['pleural_protein_ratio'] = round(pp, 2)
        if pp > 0.5:
            met.append('pleural/serum protein > 0.5')
    if have('pleural_ldh_u_l') and have('serum_ldh_u_l'):
        pl = _num(i, 'pleural_ldh_u_l') / _num(i, 'serum_ldh_u_l')
        out['pleural_ldh_ratio'] = round(pl, 2)
        if pl > 0.6:
            met.append('pleural/serum LDH > 0.6')
    if have('pleural_ldh_u_l') and have('upper_limit_ldh_u_l'):
        pu = _num(i, 'pleural_ldh_u_l') / _num(i, 'upper_limit_ldh_u_l')
        out['pleural_ldh_fraction_of_upper_limit'] = round(pu, 2)
        if pu > (2 / 3):
            met.append('pleural LDH > 2/3 of the serum upper limit of normal')
    if met:
        out['criteria_met'] = met
        out['exudate_by_lights_criteria'] = True
        return out
    missing = [k for k in ('pleural_protein_g_dl', 'serum_protein_g_dl', 'pleural_ldh_u_l',
                           'serum_ldh_u_l', 'upper_limit_ldh_u_l') if not have(k)]
    if missing:
        raise ValueError('no Light criterion is met by the inputs sent; without ' +
                         ', '.join(missing) + ' a transudate cannot be established')
    out['exudate_by_lights_criteria'] = False
    return out


formula('lights_criteria', "Light's criteria (pleural fluid exudate)",
        {'pleural_protein_g_dl': 'g/dL', 'serum_protein_g_dl': 'g/dL', 'pleural_ldh_u_l': 'U/L',
         'serum_ldh_u_l': 'U/L', 'upper_limit_ldh_u_l': 'the laboratory upper limit of normal for LDH, U/L'},
        'Exudate if pleural/serum protein > 0.5, or pleural/serum LDH > 0.6, or pleural LDH > 2/3 of '
        'the serum upper limit of normal',
        'Light RW, Macgregor MI, Luchsinger PC, Ball WC Jr. Pleural effusions: the diagnostic '
        'separation of transudates and exudates. Ann Intern Med. 1972;77:507-513.', _lights,
        lambda r: ('Exudate by the criteria.' if r['exudate_by_lights_criteria'] else
                   'Transudate by the criteria.'))
