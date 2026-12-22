# Absolute neutrophil count (ANC)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "anc"`.

| Input | Meaning |
|---|---|
| `wbc_k_ul` | WBC, thousand cells/uL |
| `neutrophils_percent` | neutrophils, % |
| `bands_percent` | bands, % (optional, default 0) |

**Formula.** ANC = WBC (cells/uL) x (neutrophils % + bands %) / 100

**Source.** Arithmetic definition used by the CTCAE neutropenia grading (U.S. National Cancer Institute, CTCAE).

The computation is `anc.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
