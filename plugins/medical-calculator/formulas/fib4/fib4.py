# The `fib4` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


def _fib4(i):
    alt = _num(i, 'alt_u_l')
    plt = _num(i, 'platelets_k_ul')
    if alt <= 0 or plt <= 0:
        raise ValueError('ALT and platelets must be positive')
    return {'fib4_index': round(_num(i, 'age_years') * _num(i, 'ast_u_l') / (plt * math.sqrt(alt)), 2)}


formula('fib4', 'FIB-4 index (liver fibrosis)',
        {'age_years': 'years', 'ast_u_l': 'AST, U/L', 'alt_u_l': 'ALT, U/L',
         'platelets_k_ul': 'platelets, thousand/uL'},
        'FIB-4 = age (years) x AST (U/L) / (platelets (10^9/L) x sqrt(ALT (U/L)))',
        'Sterling RK, Lissen E, Clumeck N, et al. Development of a simple noninvasive index to predict '
        'significant fibrosis in patients with HIV/HCV coinfection. Hepatology. 2006;43:1317-1325.', _fib4)
