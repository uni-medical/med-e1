# Alvarado score (appendicitis)

One of the 42 formulas of [`medical_calculator`](../../README.md): call it with `formula: "alvarado"`.

| Input | Meaning |
|---|---|
| `migratory_right_lower_quadrant_pain` | 0/1 |
| `anorexia` | 0/1 |
| `nausea_vomiting` | 0/1 |
| `right_lower_quadrant_tenderness` | 0/1 (2 points) |
| `rebound_tenderness` | 0/1 |
| `elevated_temperature` | 0/1 |
| `leukocytosis` | 0/1 |
| `left_shift` | 0/1 |

**Formula.** Migration 1, anorexia 1, nausea/vomiting 1, RLQ tenderness 2, rebound 1, fever 1, leukocytosis 1, left shift 1; total 0-10

**Source.** Alvarado A. A practical score for the early diagnosis of acute appendicitis. Ann Emerg Med. 1986;15:557-564. The score supports, and does not replace, the clinical assessment and imaging pathway in the current guideline.

The computation is `alvarado.py` in this directory; the calculator returns the result with this formula text and
source, so a session can see what was computed.
