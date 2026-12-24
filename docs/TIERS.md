# Persistent multi-tier memory: past the context limit

The model's context window stays the size it is. This keeps the *work* from being bounded by
it: a session can grow without limit while the agent works from a fixed-size context, rebuilt
when needed, with everything else on disk.

| Tier | Holds | Size |
|---|---|---|
| 1 Active | Goal, rules and decisions word for word, then the newest items | Fixed |
| 2 Recalled | Older pieces that match the current step | Fixed |
| 3 Archive | Every item word for word, searchable, across sessions | Disk only |

Code: `atlas/tiers.py`. Test: `benchmarks/history/longrun.py`. An agent reads a project's real
files, some twice with a newer version the second time, and then needs a function's current
signature. It is asked by name and file, or by five words of the docstring. All systems get
8,000 tokens. "Window" keeps the newest text, as an agent without memory does.

**Development was on django.** Gate, fixed before running scikit-learn, sympy and matplotlib,
at the longest session of each: found by name at least 95 of 100, by docstring words at least
85, changed functions at least 95 with at most 5 outdated, and the opening rule kept.
