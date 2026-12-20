# Check selection: the state helped only while the rule held

The [fixed-budget protocol](CHECK_SELECTION_PROTOCOL.md) gave every method
one check and at most two cost units, on the same synthetic candidates.
Each shape has 64 cases. In 48, at least one affordable check could detect
a regression. A passing check generated no verdict about unchecked behavior.

| Shape (48 detection opportunities each) | Cheapest | Exact retrieval | Full replay | Compact state |
| --- | ---: | ---: | ---: | ---: |
| Stable mixed evidence | 32 | 44 | 48 | 48 |
| One combined observation | 32 | 40 | 40 | 40 |
| Explicit revision change | 32 | 32 | 32 | 32 |
| Invisible reversal | 32 | 28 | 16 | 16 |

Stable-stage units spent across 64 cases: 80 cheapest, 94 exact retrieval,
88 full replay and compact state. The fixed budget is a ceiling, not equal
observed spend. Full replay and compact state chose identically in every
trial: that is a useful regression check for the state representation, not a
win over the equivalent inference baseline. Under hidden reversal, trusting
the old state selected **fewer** useful checks than a simple baseline. These
are authored fixture scenarios, not independent repos or performance timings.

## Implication and next probe

Do not extrapolate the stable result to the live runtime. A next experiment
should compare policies that spend part of a fixed budget distinguishing
between competing explanations, then use the observed result to select a
second check. Track detection versus cost separately from belief calibration,
and include an explicit unseen-change partition. Use cheapest- and
probability-first policies plus an exact finite lookahead control. Fit no
cost or drift thresholds on the scored fixtures.

[Sequential experimental design](https://proceedings.mlr.press/v139/foster21a.html)
uses a related idea of selecting observations based on what they can clarify;
it does not validate Atlas. [Active testing](https://proceedings.mlr.press/v139/kossen21a.html)
is also a reminder that selective observations can bias an evaluation: keep
independent grader outcomes separate from the checks chosen by the policy.

[Raw results](check_selection_results.json). No model, GPU, or paid tool was used.
