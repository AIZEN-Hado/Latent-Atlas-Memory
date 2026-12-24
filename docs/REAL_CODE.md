# Do remembered solutions still work? A test on real libraries

## Question

An agent remembers solutions that worked. Libraries move on. After a release, how many
memories are silently broken, and how many can be caught without re-running them?

## Data

Every item is executed, never simulated. `benchmarks/real/harvest.py` takes documentation
examples from up to ten real releases of a library (2019 onward), one environment per release
with dependencies resolved as of that date. An example that runs without error in the
release that documented it becomes a lesson. Every later release then runs it.

"Broken" means it raises. Printed output is not compared, so silent changes in results are
not counted.

Development: numpy, pandas, networkx, polars. Held out: the twelve libraries listed in
`benchmarks/real/libraries.json`, chosen before any of them was downloaded.

## Method

A pass/fail memory keeps "it worked". This one also keeps three things from the same run:

1. **Footprint.** Every third-party attribute, import and argument shape the code used,
   recorded while it ran (`atlas/footprint.py`), plus the names written in its text.
   After a release, one short process looks them all up. No lesson is run.
2. **Notices.** Deprecation messages printed by a run that passed, with any stated date.
3. **Shared causes.** Names mentioned by failures, which raise the risk of other lessons.

A lesson is withheld without running when something it used is gone or its notice is due.
Any re-run budget goes to the remaining lessons with the highest risk (`atlas/expiry.py`).

## Comparisons

Trust everything; re-run at random; re-run the oldest; warned first, then oldest; withhold
everything that warned; nearest in code to known failures; and a text check, which looks
up names readable from the source, then re-runs warned and old lessons.

*Exposure* is the percentage of lessons still trusted after the audit that are broken.

## Gate, fixed before the held-out libraries were downloaded

Libraries with at least 20 broken lesson-release pairs count. Ratios are geometric means
of exposure with 95% bootstrap intervals over whole libraries.

1. With no re-runs, exposure is at most half that of trusting everything (whole interval),
   and at most 1% of working lessons are withheld.
2. With no re-runs, exposure is lower than each of oldest, warned-first and
   nearest-to-failures when those re-run 10% of the archive (whole interval).
3. With no re-runs on either side, exposure is lower than the text check (whole interval).

Predictions: 1 passes, 2 passes, 3 passes narrowly or fails. Text checks nearly match on
function-style libraries. Tracing should help where methods are called on objects.

# Results

Scored once on code and a gate frozen at commit `cc34611`, before any held-out library was
downloaded. In total 6,527 lessons were run 42,940 times in 135 real environments.

**All three gate conditions passed** on the ten held-out libraries with enough breakage.
dask (2) and shapely (6) had too few failures to count.

| Condition | Exposure ratio (95% interval) |
|---|---|
| 1. No re-runs, against trusting everything | 0.22 (0.12 to 0.36); 0.9% of working lessons withheld |
| 2. No re-runs, against rivals that re-run 10% | oldest 0.32 (0.17 to 0.53); warned first 0.38 (0.20 to 0.61); nearest to failures 0.34 (0.19 to 0.54) |
| 3. No re-runs, against the text check | 0.50 (0.34 to 0.71) |

Percentage of trusted memories that are broken, with no re-runs:

| Library | Trust everything | Text check | Atlas |
|---|---:|---:|---:|
| biopython | 26.2 | 2.7 | 0.4 |
| statsmodels | 18.1 | 18.1 | 3.5 |
| scikit-image | 11.1 | 4.0 | 2.7 |
| geopandas | 5.8 | 4.7 | 2.9 |
| xarray | 5.8 | 3.4 | 3.0 |
| scikit-learn | 5.4 | 4.8 | 1.6 |
| pyarrow | 4.5 | 1.2 | 1.2 |
| scipy | 3.1 | 1.2 | 0.5 |
| astropy | 2.8 | 2.0 | 1.4 |
| sympy | 2.8 | 0.6 | 0.5 |

Looking up every footprint took 35 seconds in total. Running the lessons took 46 minutes.

## Stress tests, chosen after seeing the result

- **Counting each lesson once**, at the first release that broke it: the lookup caught
  244 of 388 (63%), with 8 false alarms among 3,669 lessons that never broke (0.2%).
  The text check caught 171 (44%).
- **Without biopython**, the easiest library: 169 of 310 (55%), against 100 (32%).
- **Without failures caused by this setup** (missing optional packages, leftover files):
  236 of 370 (64%).
- **Leaving out any one library** moves the first ratio only between 0.20 and 0.29.

## What did not hold up

- **Expiry notices.** On development data most broken lessons had warned the last time they
  passed, and this looked like the main discovery. On held-out libraries, withholding on a
  dated notice helped in two (scikit-image and shapely) and was wrong for 7% of working
  geopandas lessons. Notices and shared causes together cut exposure by a further 8% to 13%
  when 5% to 10% can be re-run. Notices should guide re-runs and should not withhold.
- **Spreading one failure to other lessons**, the original hypothesis, is a small part of
  that 8% to 13%. Most breakages in this data have their own cause.

## Limits

- Documentation examples each show one function, and include functions near removal. An
  agent's own memories may break at other rates and for other reasons.
- Only errors count. A solution that runs and returns something different is not detected
  or measured. Changed behavior and changed accepted values (such as pandas `"M"`, 71 of 74
  xarray misses) are invisible to a lookup.
- Python libraries only, and no language model was involved. This shows that stale memories
  can be found cheaply, not that an agent completes more tasks.
- Recording API use to find incompatibilities is established in software engineering, for
  example [PCART](https://arxiv.org/abs/2406.03839). Checking a memory against probes stored
  with it is also known ([DCM](https://arxiv.org/abs/2611.40585)). What may be new is building
  that check automatically from the run that created the memory, and measuring it on real
  release histories. The literature search was short, so this is not a novelty claim.

## After the held-out run

These changes came later. The held-out numbers above were produced before them.

- **A missed removal pattern, now fixed.** numpy 2 keeps some removed methods, such as
  `ndarray.itemset`, as class attributes that raise only on use. The check found them on the
  class and passed them. It now flags an attribute that was called but is no longer a method.
  This pattern accounts for 6 held-out misses (scipy, astropy, biopython).
- **Repair hints.** Of the 388 held-out memories that broke, 184 (47%) had printed a
  deprecation notice naming a replacement on their last successful run. The engine now stores
  those notices and returns them with a stale memory. This was observed after the run, so it
  is a lead, not a tested result.
- **End-to-end check.** `benchmarks/real/upgrade_demo.py` saves 13 numpy solutions under
  numpy 1.26 and recalls them under numpy 2.1, using the engine itself. It answered 12 of 13
  correctly: it picked the surviving alternative, or reported stale with the missing name and
  a hint. The miss was `uint8 + 300`, which now raises because of a behavior change that no
  name lookup can see.

## Reproduce

```sh
python3 -m benchmarks.real.harvest LIBRARY OUTPUT_DIR        # needs uv, PyPI, a sandbox
python3 -m benchmarks.real.verdict OUTPUT_DIR --split held_out
python3 -m benchmarks.real.posthoc OUTPUT_DIR benchmarks/results/real/held_out.json
python3 -m benchmarks.real.upgrade_demo                        # needs uv and PyPI
```
