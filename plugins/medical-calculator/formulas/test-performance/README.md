# Diagnostic test performance from a 2x2 table

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "test_performance"`.

| Input | Meaning |
|---|---|
| `true_positive` | count |
| `false_positive` | count |
| `false_negative` | count |
| `true_negative` | count |

**Formula.** Sensitivity = TP/(TP+FN); specificity = TN/(TN+FP); PPV = TP/(TP+FP); NPV = TN/(TN+FN); LR+ = sensitivity/(1-specificity); LR- = (1-sensitivity)/specificity; accuracy = (TP+TN)/N

**Source.** Definitions of the 2x2 measures (see STARD 2015 and the Cochrane Handbook for Diagnostic Test Accuracy reviews); computed directly from the counts you give.

The computation is `test_performance.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
