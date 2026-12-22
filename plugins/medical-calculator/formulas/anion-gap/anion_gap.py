# The `anion_gap` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


# ------------------------------------------------------------------ electrolytes and acid-base
def _ag(i):
    return {'anion_gap_mmol_l': round(_num(i, 'sodium') - _num(i, 'chloride') - _num(i, 'bicarbonate'), 1)}


formula('anion_gap', 'Serum anion gap', {'sodium': 'mmol/L', 'chloride': 'mmol/L', 'bicarbonate': 'mmol/L'},
        'Anion gap = Na - (Cl + HCO3)',
        'Arithmetic definition; the reference interval is laboratory-specific (commonly about 8-12 mmol/L '
        'without potassium).', _ag)
