# The `test_performance` formula of the medical calculator: its computation and its registration.
# formulas/__init__.py runs this file in the formula library's namespace, where formula(), _num(),
# _opt(), _yn() and the shared helpers are defined.
from __future__ import annotations


# ------------------------------------------------------------------ test performance and effects
def _test(i):
    def cell(long, short):
        return _num(i, long) if long in i else _num(i, short)
    tp, fp, fn, tn = (cell(*k) for k in (('true_positive', 'tp'), ('false_positive', 'fp'),
                                         ('false_negative', 'fn'), ('true_negative', 'tn')))
    n = tp + fp + fn + tn
    if n <= 0:
        raise ValueError('the 2x2 table is empty')
    sens = tp / (tp + fn) if tp + fn else None
    spec = tn / (tn + fp) if tn + fp else None
    ppv = tp / (tp + fp) if tp + fp else None
    npv = tn / (tn + fn) if tn + fn else None
    lrp = sens / (1 - spec) if sens is not None and spec is not None and spec < 1 else None
    lrn = (1 - sens) / spec if sens is not None and spec and spec > 0 else None
    acc = (tp + tn) / n
    prev = (tp + fn) / n
    dor = (tp * tn) / (fp * fn) if fp and fn else None
    out = {'sensitivity': round(sens, 4) if sens is not None else None,
           'specificity': round(spec, 4) if spec is not None else None,
           'ppv': round(ppv, 4) if ppv is not None else None,
           'npv': round(npv, 4) if npv is not None else None,
           'positive_likelihood_ratio': round(lrp, 2) if lrp is not None else None,
           'negative_likelihood_ratio': round(lrn, 2) if lrn is not None else None,
           'accuracy': round(acc, 4), 'prevalence': round(prev, 4),
           'youden_j': round(sens + spec - 1, 4) if sens is not None and spec is not None else None,
           'diagnostic_odds_ratio': round(dor, 2) if dor is not None else None,
           'n': int(n)}
    return out


formula('test_performance', 'Diagnostic test performance from a 2x2 table',
        {'true_positive': 'count', 'false_positive': 'count', 'false_negative': 'count', 'true_negative': 'count'},
        'Sensitivity = TP/(TP+FN); specificity = TN/(TN+FP); PPV = TP/(TP+FP); NPV = TN/(TN+FN); '
        'LR+ = sensitivity/(1-specificity); LR- = (1-sensitivity)/specificity; accuracy = (TP+TN)/N',
        'Definitions of the 2x2 measures (see STARD 2015 and the Cochrane Handbook for Diagnostic Test Accuracy '
        'reviews); computed directly from the counts you give.', _test)
