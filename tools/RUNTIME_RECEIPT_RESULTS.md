# What a runtime input receipt saves, and what it misses

On [pinned Rich](https://github.com/Textualize/rich/tree/43d3b04725ab9731727fb1126e35980c62f32377),
two live theme checks read a selector and its chosen configuration. The
[frozen probe](RUNTIME_RECEIPTS_PROTOCOL.md) independently checked each of six
synthetic changes against real source, including a selector change and an
environment override. We then measured actual reruns with unchanged executable
and source code. This was not a full project build or a learned policy.

| Reuse policy | Checks rerun / 12 | Stale passes | Median reuse phase |
| --- | ---: | ---: | ---: |
| Source-only | 0 | 3 | 0.007 ms |
| Files observed at runtime | 2 | 1 | 341 ms |
| Observed files + explicitly declared environment input | 3 | 0 | 500 ms |
| Invalidate on any fixture input change | 10 | 0 | 2,166 ms |
| Always rerun | 12 | 0 | 2,603 ms |

Each phase median uses five repetitions with rotated arm order. The times
include receipt validation and selected subprocess checks, excluding setup,
receipt creation, and independent grading. Subprocess startup is part of the
cost in this fixture. Counts are one suite, not five independent suites.

The useful distinction: watching the files found the selected theme and path
switch, but it missed an environment override. Binding that known override
prevented the stale pass here and left unrelated changes reusable. A read
trace is not proof of completeness. The probe did not discover the environment
key by itself; it used an explicit declaration. Code, test logic, and the
interpreter were held fixed. This is not a general build-safety guarantee,
privacy proof, or model improvement.

`python3 -m tools.runtime_receipts_probe` reproduces the experiment.
[Raw cases and timings](runtime_receipt_results.json). Before wiring this
into persisted reuse, make observed inputs and explicit declarations part of
one versioned receipt, check it in a fresh process, and fall back to a live
check if coverage is unknown. Include receipt setup time and dependency drift.
