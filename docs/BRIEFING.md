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

**Result: passes in both sets, and in every one of the 18 projects.** Relevant share of three
past tasks shown, scored once after commit `bcc237c`:

| | Description only | With predicted files | Gain (95% interval) |
|---|---:|---:|---:|
| Python, 3,392 tasks, full | 34.3% | 55.0% | +20.6 (19.5 to 21.8) |
| Python, leak-free | 20.6% | 31.1% | +10.6 (9.6 to 11.6) |
| Other languages, 2,883 tasks, full | 35.5% | 56.0% | +20.4 (19.2 to 21.6) |
| Other languages, leak-free | 22.2% | 34.0% | +11.8 (10.8 to 12.9) |

The chance that at least one of the three is relevant rises less: 60.5% to 67.2% in Python and
62.4% to 69.2% elsewhere (full), 41.1% to 42.9% and 42.7% to 46.8% (leak-free). "Relevant"
means a shared file. It does not show that reading the commit helps.

## How the parts fit

| Layer | Holds | Module |
|---|---|---|
| Briefing | A few lines rebuilt for each task | `atlas/session.py` |
| Notes | What a session learned, with a status worked out on each read | `atlas/session.py` |
| Project history | Past commits, their files and tests, and moved files | `atlas/locate.py`, `atlas/where.py` |

`python3 -m atlas.session REPO begin "task"` prints the briefing, and `finish` saves a note.
`python3 -m atlas.server REPO` offers the same to agents over MCP, for example:
`claude mcp add atlas -- python3 -m atlas.server /path/to/project`, run from this folder or
with this folder on PYTHONPATH.

A note's status compares the files it is about with their content when it was saved, following
moves. A rebase or branch switch relearns the commits and keeps the notes. Notes that look
like they contain a key or password are refused, though a pattern check cannot catch them all.

Not measured yet: whether the notes themselves help, since no recorded agent sessions were
available. Note statuses are tested on small repositories only. Library footprints and learned
conditions (`atlas/engine.py`) are not part of the briefing yet.
