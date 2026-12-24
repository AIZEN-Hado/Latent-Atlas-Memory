# Agent test: does checked memory help a real coding agent? (not yet run)

Footprints find stale memories ([REAL_CODE.md](REAL_CODE.md)). This test asks the question that
matters: after a library upgrade, does an agent finish more tasks with them?

## Design

- **Tasks.** Documentation examples that worked in release A of a library, with their printed
  output recorded there. The agent must produce code that runs in release B and prints the
  same output, after normalising number formatting. Half the tasks have memories that broke
  between A and B, and half have memories that still work, so excess caution costs points.
- **Libraries.** New ones, not used in any earlier tuning or test, fixed before any run.
- **Conditions.** One fixed model and prompt, with one attempt plus one retry after seeing
  the error:
  1. no memory: the task and the library version only
  2. plain memory: also the remembered code
  3. checked memory: also Atlas's status, the missing names and the library's hints
- **Measures.** Tasks passed; how often remembered code was run and failed; tokens used.
  95% intervals by bootstrap over tasks.
- **Gate.** Condition 3 passes more tasks than condition 2, with the whole interval above zero.
  On tasks whose memory still works, it passes at least as many as condition 2.

## Size and cost

About 200 tasks, 3 conditions and up to 2 calls each: roughly 1,200 model calls and 2 to 3
million tokens. Cost depends on the model chosen. It needs the owner's approval and a model
reached without pasting a key into chat, such as a connected AI gateway.

# No-model floor (run first)

Before paying for a model: how much can the memory fix by itself? `benchmarks/agent/floor.py`
scores five fixed policies on the same tasks, from replaying the old code to rewriting it
from the library's own deprecation notices and error messages (`atlas/repair.py`). A rewrite
counts only if it prints what the lesson printed before, after normalising number formatting,
numpy 2 scalar reprs and two pandas 3 defaults.

Development libraries (numpy, pandas, networkx; polars had 9 broken tasks, fewer than 10):

| Policy | Broken memories fixed | Broken code run | Working memories kept |
|---|---:|---:|---:|
| replay | 0% | 100% | 94.4% |
| checked (skip flagged) | 0% | 42.5% | 93.8% |
| checked_repair (skip flagged, rewrite from saved notices) | 17.5% | 42.5% | 93.8% |
| checked_probe (run flagged only when no saved fix) | 26.3% | 90.0% | 94.4% |
| replay_repair (always run, then rewrite) | 26.3% | 100% | 94.4% |

## Gate, fixed before the fresh libraries were collected

Fresh libraries: matplotlib, babel, PyWavelets, mpmath, attrs, pint, marshmallow and
more-itertools. Libraries with at least 10 broken tasks count. Intervals are 95% bootstraps
over tasks within each library.

1. `checked_probe` fixes at least 10% of broken memories, with the lower bound above 5%.
2. On memories that still work, `checked_probe` minus `replay` has a lower bound of at least
   -2 points.
3. `checked_repair` runs broken code in at most 60% of broken tasks (upper bound).

Predictions: all three pass. Fix rates will be lower than development, because the repair
patterns were written while reading numpy and pandas notices.

**Harness fix after the freeze, before any fresh result was scored.** The first fresh
collection showed two setup bugs. Examples ran without their module's own names, which
doctest provides, so almost none of the more-itertools, babel, attrs or marshmallow examples
worked. Also, importing matplotlib's test package aborted its collection. Both are fixed in
`benchmarks/real/worker.py` and that collection was discarded. Only counts of working
examples were seen. The gate and policies are unchanged. Development data was collected
before the fix, which matters little there because those examples name `np.` and `pd.`.

## Result on the fresh libraries: gate failed, test underpowered

Scored once on frozen code (commit `8859e91`). Only babel had 10 or more broken tasks, with 18.
The others had 0 to 4, because their examples rarely broke across releases or few of them ran.

| Condition | Result |
|---|---|
| 1. `checked_probe` fixes at least 10% | **Fail**: 0 of 18 |
| 2. No harm to working memories | Pass: 18 of 18 kept |
| 3. `checked_repair` runs broken code in at most 60% | **Fail**: 67% (44% to 89%) |

None of the 18 babel breaks had printed a deprecation notice, so there was nothing to repair
from. They were not deprecations: examples relied on names babel had imported incidentally
(`date`, `time`), on a private module (`babel._compat`), or on a dependency it dropped (`pytz`).

What this says:

- The 26% repair rate on development libraries (numpy, pandas, networkx) is development
  evidence only. It has not been confirmed on libraries it was not written against.
- Repair from hints works only where a library warns before it removes something. Many
  breakages give no warning.
- A useful confirmation needs libraries chosen for frequent, announced breaking changes.
  The 12 libraries from the footprint test had 388 breaks, and 47% had hints. They were not
  used to write the repair rules, but six scipy notices were read beforehand, so they are
  not fully fresh.
