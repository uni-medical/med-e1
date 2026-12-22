# FIB-4 index (liver fibrosis)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "fib4"`.

| Input | Meaning |
|---|---|
| `age_years` | years |
| `ast_u_l` | AST, U/L |
| `alt_u_l` | ALT, U/L |
| `platelets_k_ul` | platelets, thousand/uL |

**Formula.** FIB-4 = age (years) x AST (U/L) / (platelets (10^9/L) x sqrt(ALT (U/L)))

**Source.** Sterling RK, Lissen E, Clumeck N, et al. Development of a simple noninvasive index to predict significant fibrosis in patients with HIV/HCV coinfection. Hepatology. 2006;43:1317-1325.

The computation is `fib4.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
