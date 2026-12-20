# A diagnostic helps only when its link to the failure holds

The [frozen two-step probe](ADAPTIVE_DIAGNOSTIC_PROTOCOL.md) gives each arm
three synthetic cost units and at most two invocations. The initial diagnostic
can suggest which live check to run, but cannot itself detect the regression.
A separate executable function scores live checks. Each row has four
detection opportunities and two no-failure cases.

| Scenario | Cheapest fixed | Immediate greedy | Diagnose then check | Exact lookahead |
| --- | ---: | ---: | ---: | ---: |
| Truthful diagnostic; broad check too costly | 2/4 | 2/4 | 4/4 | 4/4 |
| Truthful diagnostic; broad check affordable | 2/4 | 4/4 | 4/4 | 4/4 |
| Plausible-looking diagnostic secretly reversed | 2/4 | 2/4 | 0/4 | 0/4 |
| Diagnostic explicitly unavailable | 2/4 | 2/4 | 2/4 | 2/4 |

In the truthful narrow case, greedy spent 16 units over all six trials and
lookahead spent 18 under the same cap. With the hidden reversal, the adaptive
arms detected contradictions after running the second check, when no budget
remained. With an explicitly unavailable signal they fell back to fixed
ordering before spending the rest. Exact lookahead is optimal only for its
provided hypothesis model, not the hidden scoring distribution.

The decision is therefore conditional: a forecast can guide a diagnostic
sequence, but only when the diagnostic has a trustworthy and current
connection to the failure. Do not replace an affordable broad check just
because a cheap observation looks informative. Next, test on a pinned benign
real source fixture with an observed diagnostic and an independent behavioral
grader; include a plausible misleading signal, not just a missing one.
The hypothesis table was supplied here and never learned. Six trials per
shape do not establish real-task benefit or statistical robustness.

[Raw counts](adaptive_diagnostic_results.json). No paid compute or model.
