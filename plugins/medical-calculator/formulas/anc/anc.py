# The `anc` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _anc(i):
    wbc = _num(i, 'wbc_k_ul')
    pct = _num(i, 'neutrophils_percent') + _opt(i, 'bands_percent', 0.0)
    return {'absolute_neutrophil_count_cells_ul': round(wbc * 1000 * pct / 100, 0)}


formula('anc', 'Absolute neutrophil count (ANC)',
        {'wbc_k_ul': 'WBC, thousand cells/uL', 'neutrophils_percent': 'neutrophils, %',
         'bands_percent': 'bands, % (optional, default 0)'},
        'ANC = WBC (cells/uL) x (neutrophils % + bands %) / 100',
        'Arithmetic definition used by the CTCAE neutropenia grading (U.S. National Cancer Institute, CTCAE).',
        _anc)
