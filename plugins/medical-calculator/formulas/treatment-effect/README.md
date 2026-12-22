# Effect size from a two-group outcome table

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "treatment_effect"`.

| Input | Meaning |
|---|---|
| `events_exposed` | events in treated/exposed group |
| `total_exposed` | group size |
| `events_unexposed` | events in control/unexposed group |
| `total_unexposed` | group size |

**Formula.** Risk = events/total; RR = risk_exposed/risk_unexposed; ARR = risk_unexposed - risk_exposed; RRR = 1 - RR; NNT = 1/|ARR|; OR = (a x d)/(b x c) with the observed cell counts

**Source.** Arithmetic definitions of effect measures (see a clinical epidemiology text, e.g. Fletcher, Fletcher & Fletcher, Clinical Epidemiology, for the measures and their interpretation).

The computation is `treatment_effect.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
