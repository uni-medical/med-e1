# The `mean_arterial_pressure` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _map(i):
    return {'mean_arterial_pressure_mmhg': round((_num(i, 'systolic') + 2 * _num(i, 'diastolic')) / 3, 1)}


formula('mean_arterial_pressure', 'Mean arterial pressure',
        {'systolic': 'mm Hg', 'diastolic': 'mm Hg'},
        'MAP = (SBP + 2 x DBP) / 3', 'Arithmetic definition.', _map)
