# A source dependency edge recovers an indirect formatting failure

This [controlled probe](CLICK_DEPENDENCY_PROTOCOL.md) ran behavior checks against
temporary snapshots of [pinned Click](https://github.com/pallets/click/tree/934813e4d421071a1b3db3973c02fe2721359a6e).
Changing the imported helper `term_len` broke table widths without changing
`measure_table`. A cosmetic rewrite in the unrelated row function made the
text-only signal more misleading.

| Assigned budget excludes broad check | Direct text scope | Direct syntax-tree scope | Dependency scope | Hand-declared footprint |
| --- | ---: | ---: | ---: | ---: |
| Direct mutation | 2/2 | 2/2 | 2/2 | 2/2 |
| Helper-only mutation | 1/2 | 1/2 | 2/2 | 2/2 |
| Helper and cosmetic edit | 0/2 | 1/2 | 2/2 | 2/2 |
| Preexisting helper fault | 1/2 | 1/2 | 1/2 | 1/2 |
| Both groups broken | 2/4 | 2/4 | 2/4 | 2/4 |

Two trials per case counterbalance fallback order. These are affected groups
found, not unique bugs or independent repositories. In helper-only and cosmetic
cases the diagnostic policies used six assigned units across two trials; fixed
order used four and found 1/2 in each. If a broad check fit, both dependency
policies and broad-first detected all affected groups at the same assigned
cost. This does not report wall-clock savings.

Static dependency lookup tied the hand-declared footprint in every case. It
only knows some direct calls and explicit local imports in these two files,
and the receipt binds those files rather than all real runtime inputs.
Where analysis is incomplete or the receipt does not match, preserve uncertainty.
No learned memory benefit is established.

[Raw counts](click_dependency_results.json). Run
`python3 -m tools.click_dependency_diagnostic` to reproduce.
Next: bind check evidence to actual observed dependencies on a distinct repo,
test runtime inputs static analysis cannot see, and measure check costs before
using the signal to skip work. No GPU or spending.
