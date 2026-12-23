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
