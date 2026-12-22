# Glasgow Coma Scale

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "gcs"`.

| Input | Meaning |
|---|---|
| `eye` | 1-4 |
| `verbal` | 1-5 |
| `motor` | 1-6 |

**Formula.** GCS = eye (1-4) + verbal (1-5) + motor (1-6); total 3-15

**Source.** Teasdale G, Jennett B. Assessment of coma and impaired consciousness. Lancet. 1974;2:81-84.

The computation is `gcs.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
