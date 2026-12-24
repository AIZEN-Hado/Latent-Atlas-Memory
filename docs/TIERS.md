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

## Result

Run once on the three gated projects, on the code in `815409b`. Out of 100 questions each, at
the longest session, with an 8,000-token context:

| Project | Session | By name | By docstring words | Changed functions | Same, outdated copy shown | Window, by name |
|---|---:|---:|---:|---:|---:|---:|
| django (development) | 4.0M tokens | 100 | 93 | 100 | 8 | 0 |
| scikit-learn | 4.0M | 100 | 88 | 100 | 5 | 1 |
| sympy | 4.0M | 100 | **83** | 100 | 2 | 0 |
| matplotlib | 2.6M | 100 | 90 | 100 | 3 | 0 |

**The gate failed on one of its conditions:** sympy found 83 by docstring words, below 85. The
others passed. The opening rule was always kept, and the window had lost it by 50,000 tokens.
The slowest context took 49 ms, and the archive took 25 to 39 MB.

Knowing when a file was replaced matters. The same search without it ("plain") found 94 to 98
of the changed functions but also showed an outdated signature 77 to 98 times. The few
outdated copies left come from older text in files that were not read again, or that quote it.

## Limits

- These are lookups with a right answer. They show the needed text is in the context, not
  that an agent uses it well or finishes more work.
- Recall matches words. A question that shares no words with the text will miss it. The agent
  can still search with other words or open an item by number.
- The model's own window is unchanged. A single step that needs more than the window at once
  still does not fit.
- The hooks follow the Claude Code documentation as read on 2026-12-24 and are tested with
  simulated events, not inside Claude Code. The agent's own replies are not archived.
- Two sessions running at once in one project share the archive. `memory_keep` then writes to
  whichever was active last.
- Blanking secrets is pattern matching and will miss some. The archive is never pruned.

## Turn it on

```sh
python3 -m atlas.hook settings      # add the output to the project's .claude/settings.json
claude mcp add atlas -- env PYTHONPATH=/path/to/latent-atlas-memory python3 -m atlas.server /path/to/project
```
