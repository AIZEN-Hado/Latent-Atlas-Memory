# Changed code and failing behavior are not the same thing

We ran independent behavioral checks against two formatting functions from
[pinned Click 8.1.8](https://github.com/pallets/click/tree/934813e4d421071a1b3db3973c02fe2721359a6e).
The [frozen experiment](CLICK_SCOPE_PROTOCOL.md) used controlled defects,
verified harmless rewrites and a source-text change diagnostic. The upstream
repository was not modified. The scorer ran both check groups; policies were
evaluated by replaying only their selected groups under assigned costs.

| Where a broad check did not fit | Fixed order | Trust changed function | Require a matching clean receipt |
| --- | ---: | ---: | ---: |
| Fresh controlled regression | 2/4 | 4/4 | 4/4 |
| Preexisting regression; latest edit harmless | 2/4 | 0/4 | 2/4 |
| Same setup with an old clean receipt from other bytes | 2/4 | 0/4 | 2/4 |
| Two failing groups | 4/8 | 4/8 | 4/8 |

The guard did **not** rescue old regressions; it prevented the bad diagnostic
from doing worse than fixed order. In the fresh case it spent 12 cost units
across four trials, versus eight for fixed order. If a broad check fit, taking
it found all affected groups and the guard did not outperform broad-first.
A correct source diff can be a misleading diagnostic because it identifies
what changed most recently, not what caused current failures.

The whole fixture held dependencies and the test environment fixed. The
receipt binds source contents only; real reuse would need trustworthy test,
dependency, configuration and environment provenance. A clean receipt
does not establish that an isolated changed function caused a regression.
Tests covered two functions in one source project. Assigned costs are not
measured runtime, and there is no learned model or evidence of generalization.

Reproduce with `python3 -m tools.click_scope_diagnostic`. See
[per-shape summary](click_scope_summary.json). No paid compute was used.

Next: use a held-out dependency change whose failing behavior is *not* in
the edited function. Test whether a verified dependency map or an uncertain
fallback helps at equal observed check time, before integrating a learned
test selector.
