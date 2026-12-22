# Alveolar-arterial oxygen gradient

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "aa_gradient"`.

| Input | Meaning |
|---|---|
| `pao2_mmhg` | PaO2, mm Hg |
| `paco2_mmhg` | PaCO2, mm Hg |
| `fio2` | fraction or percent, default 0.21 |
| `pio2_mmhg` | inspired O2 tension, mm Hg (alternative to fio2 + atmospheric pressure) |
| `respiratory_exchange_ratio` | R, default 0.8 |
| `atmospheric_pressure_mmhg` | default 760 |

**Formula.** PAO2 = FiO2 x (Patm - 47) - PaCO2/R, or PAO2 = PiO2 - PaCO2/R; A-a gradient = PAO2 - PaO2

**Source.** Alveolar gas equation (standard respiratory physiology; see a physiology text for the derivation).

The computation is `aa_gradient.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
