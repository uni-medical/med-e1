# Corrected QT interval (Bazett, Fridericia, Framingham, Hodges)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "qtc"`.

| Input | Meaning |
|---|---|
| `qt_ms` | QT, ms |
| `heart_rate` | beats/min (or rr_ms) |

**Formula.** QTc Bazett = QT / sqrt(RR); Fridericia = QT / RR^(1/3); Framingham = QT + 154 x (1 - RR); Hodges = QT + 1.75 x (HR - 60); RR = 60 / HR, in seconds

**Source.** Bazett HC. An analysis of the time-relations of electrocardiograms. Heart. 1920;7:353-370; Fridericia LS. Acta Med Scand. 1920;53:469-486. Compare the result with the upper limit of normal for age and sex in the current cardiology guideline; Bazett overcorrects at high rates.

The computation is `qtc.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
