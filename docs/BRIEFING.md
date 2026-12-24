# The briefing: one memory an agent can use

## Which past tasks to show

A briefing has room for about three past tasks. A past task counts as relevant when it changed
a source file that the new task really changes (`benchmarks/history/lessons.py`). Ranking by
similar description alone is compared with adding the overlap between a past task's files and
the files the learning memory predicts for the new task.

Development (django, sympy, pytest; 1,200 tasks), relevant share of three shown:

| | Description only | With predicted files (weight 1) |
|---|---:|---:|
| Full descriptions | 31.3% | 52.2% |
| Leak-free descriptions | 14.3% | 24.1% |

**Gate, fixed before the other 18 projects were run on this question:** with weight 1, the
relevant share rises by more than 5 points (lower bound) for full and for leak-free
descriptions, in both the Python set and the other-language set. Prediction: passes. These
projects were scored earlier for file finding, but not for this.
